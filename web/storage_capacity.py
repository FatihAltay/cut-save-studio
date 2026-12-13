"""Single-process, shared upload/render admission; not a filesystem quota.

Reservations cover future disk growth, not bytes already on disk. Existing and
abandoned files remain charged after restart; recovered jobs must be readmitted.
All callers share state.gate. External processes and writes between watchdog
samples still require a deployment-level disk/process quota.
"""
from dataclasses import dataclass
from pathlib import Path
import shutil
import threading
import time
from fastapi import HTTPException

DISK_HEADROOM = 128 * 1024 * 1024
DEFAULT_PROCESSING_BASE = 256 * 1024 * 1024
STALL_SECONDS = 300
# Hot paths (every upload stream chunk, the 100 ms render watchdog) reuse the
# last full scan for this long. Growth inside reserved folders is still added
# live; actual free disk is always measured live.
USED_REFRESH_SECONDS = 5


class StorageBudgetExceeded(ValueError):
    pass


def folder_bytes(folder):
    total = 0
    for path in Path(folder).rglob('*'):
        try:
            if path.is_file():
                total += path.stat().st_size
        except FileNotFoundError:
            continue
    return total


def processing_budget(items, requested=None, copy_bytes=0):
    """A disclosed workspace ceiling, deliberately NOT an output-size estimate.

    CRF/lossless output, repeated clips, photos and codec passes have variable
    size. A caller can request a larger ceiling, subject to current admission.
    """
    if requested is not None:
        if type(requested) is not int or requested <= copy_bytes:
            raise HTTPException(422, 'invalid_processing_budget')
        return requested
    return DEFAULT_PROCESSING_BASE + 2 * sum(item['bytes'] for item in items) + copy_bytes


@dataclass
class Reservation:
    budget: int
    folders: tuple
    baseline: int
    kind: str


class StorageCapacity:
    def __init__(self, state):
        self.state = state
        self.reservations = {}
        self._used_cache = None  # (monotonic time, used bytes, written per reservation)

    def _used(self, written, fresh):
        now = time.monotonic()
        cache = self._used_cache
        if fresh or cache is None or now - cache[0] > USED_REFRESH_SECONDS:
            used = self.state.disk_bytes()
            self._used_cache = (now, used, dict(written))
            return used
        _, base, seen = cache
        return base + sum(max(0, value - seen.get(key, 0)) for key, value in written.items())

    def _snapshot(self, fresh=True):
        # Measure materialized reservations BEFORE total/free. Growth between
        # scans is charged conservatively rather than credited before it exists.
        written = {key: max(0, sum(folder_bytes(p) for p in row.folders) - row.baseline)
                   for key, row in self.reservations.items()}
        remaining = sum(max(0, row.budget - written[key])
                        for key, row in self.reservations.items())
        used = self._used(written, fresh)
        free = shutil.disk_usage(self.state.ROOT).free
        logical = self.state.MAX_DISK - used - remaining
        physical = free - DISK_HEADROOM - remaining
        available = max(0, min(logical, physical))
        reason = ('physical_storage_headroom' if physical <= logical else 'logical_storage_limit')
        return dict(available_processing_bytes=available, outstanding_reserved_bytes=remaining,
                    used_bytes=used, free_bytes=free, safety_floor_bytes=DISK_HEADROOM,
                    logical_limit_bytes=self.state.MAX_DISK, limiting_reason=reason,
                    admission_available=min(logical, physical) > 0), written, min(logical, physical)

    def describe(self):
        with self.state.gate:
            try:
                result, _, _ = self._snapshot()
                return {**result, 'reason': None if result['admission_available'] else result['limiting_reason']}
            except OSError:
                return dict(available_processing_bytes=0, admission_available=False,
                            reason='capacity_unavailable', safety_floor_bytes=DISK_HEADROOM,
                            logical_limit_bytes=self.state.MAX_DISK)

    def require_room(self, additional=0, fresh=True):
        with self.state.gate:
            try:
                snapshot, _, available = self._snapshot(fresh)
            except OSError:
                raise HTTPException(507, 'capacity_unavailable') from None
            if additional > available:
                raise HTTPException(507, 'temporary_storage_full', headers={
                    'X-SCS-Available-Processing-Bytes': str(snapshot['available_processing_bytes']),
                    'X-SCS-Capacity-Reason': snapshot['limiting_reason']})
            return snapshot

    def reserve(self, key, budget, folders, kind):
        with self.state.gate:
            if key in self.reservations:
                raise RuntimeError('duplicate_storage_reservation')
            if type(budget) is not int or budget < 1:
                raise HTTPException(422, 'invalid_processing_budget')
            paths = tuple(dict.fromkeys(Path(p) for p in folders))
            try:
                baseline = sum(folder_bytes(p) for p in paths)
            except OSError:
                raise HTTPException(507, 'capacity_unavailable') from None
            self.require_room(budget)
            self.reservations[key] = Reservation(budget, paths, baseline, kind)

    def release(self, key):
        with self.state.gate:
            # Released growth stays on disk but leaves the live delta: rescan next.
            if self.reservations.pop(key, None) is not None:
                self._used_cache = None

    def check(self, key):
        with self.state.gate:
            if key not in self.reservations:
                raise StorageBudgetExceeded('processing_reservation_missing')
            try:
                _, written, available = self._snapshot(fresh=False)
            except OSError:
                raise StorageBudgetExceeded('capacity_unavailable') from None
            if written[key] > self.reservations[key].budget:
                raise StorageBudgetExceeded('processing_storage_budget_exceeded')
            if available < 0:
                raise StorageBudgetExceeded('temporary_storage_full')


def capacity_for(state):
    with state.gate:
        if not hasattr(state, 'storage_capacity'):
            state.storage_capacity = StorageCapacity(state)
        return state.storage_capacity


class ProcessingGuard:
    """Disk/output checks and bounded inactivity; no total render-time cutoff."""
    def __init__(self, capacity, key, owner, stall_seconds=STALL_SECONDS):
        self.capacity, self.key, self.owner = capacity, key, owner
        self.stall_seconds = stall_seconds
        self.stop = threading.Event()
        self.reason = None
        self.thread = None
        self.last_activity = None
        self.last_progress = None

    def activity(self):
        sample = self.owner.activity() if hasattr(self.owner, 'activity') else None
        row = self.capacity.reservations.get(self.key)
        temporary = []
        if row:
            for folder in row.folders:
                for path in Path(folder).rglob('*'):
                    if path.name == 'input.bin' or path.name.startswith('.scs-index-'):
                        try: temporary.append((str(path), path.stat().st_size))
                        except FileNotFoundError: pass
        return sample, tuple(sorted(temporary))

    def check(self):
        if self.reason: raise StorageBudgetExceeded(self.reason)
        try:
            self.capacity.check(self.key)
            if hasattr(self.owner, 'check_output_limits'): self.owner.check_output_limits()
            activity = self.activity()
            now = time.monotonic()
            if activity != self.last_activity or self.last_progress is None:
                self.last_activity, self.last_progress = activity, now
            elif now-self.last_progress > self.stall_seconds:
                raise StorageBudgetExceeded('processing_stalled')
        except Exception as exc:
            self.reason = str(exc) if isinstance(exc, ValueError) else 'capacity_unavailable'
            self.owner.cancel()
            raise StorageBudgetExceeded(self.reason) from None

    def start(self):
        self.check()
        def watch():
            while not self.stop.wait(.1):
                try: self.check()
                except StorageBudgetExceeded: return
        self.thread = threading.Thread(target=watch, name='storage-'+self.key, daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()
        if self.thread is not None: self.thread.join()


def editor_quote(spec, items, *, preview=False, comparison=False, available=None):
    """Plan-aware estimate plus a separate enforceable workspace ceiling.

    Bitrate targets are estimates, never exact output promises. Fixed-quality
    codecs use a deliberately generous raw-frame envelope. Unindexed videos use
    their full source duration per clip instead of assuming constant frame rate.
    """
    import math
    from edit_engine import FIXED_QUALITY_VIDEO, LOSSLESS_AUDIO
    sources = {ref.source_id: (ref, item) for ref, item in zip(spec.sources, items)}
    duration = 0.0
    frames = 0
    pixels = 0
    known = True
    for clip in spec.clips:
        ref, item = sources[clip.source_id]
        metadata = item.get('metadata', {})
        indexed = item.get('index')
        count = clip.end_frame - clip.start_frame
        frames += count
        try:
            if indexed is not None:
                seconds = indexed.boundary(clip.end_frame) - indexed.boundary(clip.start_frame)
                width, height = indexed.width, indexed.height
            elif item['kind'] == 'photo':
                seconds = count / 30
                width, height = metadata.get('width'), metadata.get('height')
            else:
                seconds = float(metadata.get('duration') or 0)
                width, height = metadata.get('width'), metadata.get('height')
            if not math.isfinite(seconds) or seconds <= 0:
                known = False
            else:
                duration += seconds
            width, height = spec.width or int(width or 0), spec.height or int(height or 0)
            pixels = max(pixels, width * height)
        except (ValueError, TypeError, IndexError):
            known = False
    # The renderer's canvas comes from the first declared source (unless
    # explicitly overridden), even if that source has no selected clip.
    first_item = next(iter(sources.values()))[1]
    first_index = first_item.get('index')
    first_meta = first_item.get('metadata', {})
    first_width = spec.width or getattr(first_index, 'width', first_meta.get('width'))
    first_height = spec.height or getattr(first_index, 'height', first_meta.get('height'))
    if first_width and first_height:
        pixels = (int(first_width) + int(first_width)%2) * (int(first_height) + int(first_height)%2)
    if comparison:
        duration = min(duration, 5)
    codec = 'H.264' if preview else spec.video_codec
    estimate = None
    basis = 'source_bytes_fallback'
    if codec in FIXED_QUALITY_VIDEO and pixels > 0:
        estimate = math.ceil(frames * pixels * 8 * 1.1)
        basis = 'raw_frame_envelope'
    elif known and duration > 0:
        audio_kbps = 3072 if spec.audio_codec in LOSSLESS_AUDIO else (spec.audio_bitrate or 320)
        rate = 1200 if preview else spec.bitrate_kbps
        estimate = math.ceil(duration * (rate + audio_kbps) * 1000 / 8 * 1.1)
        if spec.compression == 'target' and not preview and spec.target_mb:
            estimate = math.ceil(spec.target_mb * 1_000_000 * 1.1)
        if comparison:
            estimate += math.ceil(duration * (20_000 + audio_kbps) * 1000 / 8 * 1.1)
        basis = 'timeline_bitrate_estimate'
    # New photo proxies are lossless, stored beside their input. Reserve their
    # uncompressed yuv420p envelope plus PNG conversion instead of input size.
    photo_scratch = 0
    for ref, item in sources.values():
        if item['kind'] != 'photo':
            continue
        count = round((3 if ref.photo_seconds is None else ref.photo_seconds) * 30)
        if count in item.get('photo_indexes', {}):
            continue
        metadata = item.get('metadata', {})
        area = int(metadata.get('width') or 0) * int(metadata.get('height') or 0)
        if area:
            photo_scratch += math.ceil(area * (count * 1.5 + 4) * 1.1)
    from web.output_policy import video_quote
    include_audio = bool(spec.layers and spec.layers.music) or any(
        getattr(item.get('index'), 'has_audio', item.get('metadata', {}).get('has_audio', False))
        for source_id, (_, item) in sources.items() if any(c.source_id==source_id for c in spec.clips))
    output = video_quote(duration=duration if known else None, video_codec=codec,
                         audio_codec='AAC' if preview else spec.audio_codec,
                         bitrate_kbps=1200 if preview else spec.bitrate_kbps,
                         audio_bitrate=spec.audio_bitrate, include_audio=include_audio,
                         container='MP4' if preview else spec.container, frames=frames, pixels=pixels,
                         target_mb=spec.target_mb if spec.compression=='target' and not preview else None, available=available)
    estimate = output['estimated_output_bytes']
    default = (DEFAULT_PROCESSING_BASE + 2 * estimate if estimate is not None
               else processing_budget(items)) + photo_scratch
    if comparison and duration > 0:
        default += math.ceil(duration * (20_000 + 320) * 125 * 1.1)
    requested = spec.processing_budget_bytes
    return dict(processing_budget_bytes=requested if requested is not None else default,
                budget_basis='explicit' if requested is not None else output['output_estimate_kind'],
                estimated_photo_scratch_bytes=photo_scratch, **output)


def preparation_budget(item, *, preview=True, photo_seconds=None, requested=None):
    if requested is not None:
        return processing_budget([item], requested)
    import math
    metadata = item.get('metadata', {})
    if item['kind'] == 'photo':
        frames = round((3 if photo_seconds is None else photo_seconds) * 30)
        area = int(metadata.get('width') or 0) * int(metadata.get('height') or 0)
        if area:
            scratch = 0 if frames in item.get('photo_indexes', {}) else math.ceil(area * (frames * 1.5 + 4) * 1.1)
            return DEFAULT_PROCESSING_BASE + scratch + (math.ceil(frames/30*1_000_000*2) if preview else 0)
    try:
        duration = float(metadata.get('duration') or 0)
    except (ValueError, TypeError):
        duration = 0
    if math.isfinite(duration) and duration > 0:
        # Proxy CRF output varies. 8 Mbit/s with 2x slack is an allocation
        # heuristic; exceeding it fails safely and can be retried explicitly.
        return DEFAULT_PROCESSING_BASE + (math.ceil(duration * 1_000_000 * 2) if preview else 0)
    return processing_budget([item])
