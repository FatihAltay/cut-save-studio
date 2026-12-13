# v5 shared validation candidate

Code commit efe7295. Local test build only; installed beta15 untouched.

- media_validation.decode_media is shared by web/download validation and
  EditRenderer final-output validation. Both map every video/audio stream,
  retain -xerror and local protocols, and decode the full duration.
- One bounded portable-CPU full retry follows a failed primary decode.
  Cancellation never starts recovery. Two failed decodes never publish output.
  Original and final stderr and both exit codes remain available.
- Desktop MP4/MOV-only video output plans now request MP4-compatible source audio.
  Cache identity includes container preference to prevent reusing cached Opus
  after switching to MP4. The source quality/FPS selection is preserved.
- H264/AAC with full video and Auto codecs uses the existing lossless remux path,
  avoiding the previous H264/Opus -> H264/AAC full encode (935s in rejected v4).

44 regression tests pass, including a real renderer test injecting a failed
primary decode, a successful complete fallback, permanent-failure nonpublication,
cancellation, truncated-media rejection, and audio-preference cache invalidation.
Frozen runtime check exit0. Eight packaged modules match tested source bytecode.

Reported video https://youtu.be/Zy_5LqLx2LU passed the real desktop
WorkspaceSession + DownloadQueue test in 511.41 seconds (8m31s).
Scope: source parent modules, frozen v5 worker, bundled FFmpeg 8.1.2; no GUI.
Full MP4 Auto output: 1920x1080, H264/AAC, 1060.826621 seconds,
31,643 frames, 239,031,536 bytes, strict full-stream decode exit 0.
Method remux: no full re-encode. Source validation required its bounded
portable retry. Evidence: evidence/v5-desktop-core/acceptance.json.
SHA256: 3f30ddc1ba05b81ef537b0987207b6524fba6fb43525459191ef2c7ed16748f3.

GUI acceptance subsequently PASSED for the reported full 1080p MP4 case.
See YOUTUBE_GUI_V5_ACCEPTANCE.md for exact scope and remaining decoder risk.
Independent portable full decode passed in 271.71s; normal decode still crashed.

The underlying intermittent decoder behavior is unresolved. Shared validation
is a consistent guarded recovery path, not a guarantee that damaged media or a
failing runtime will pass. No access-control bypass or publication is included.


