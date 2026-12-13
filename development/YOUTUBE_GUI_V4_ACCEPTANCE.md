# v4 expanded acceptance - 2026-11-06

Live GUI: exact test executable under youtube-local-test-v4, window3679786.
Entered https://youtu.be/Zy_5LqLx2LU; selected Full/1080p/MP4/FPSAuto/videoAuto/audioAuto.
Output is isolated test-user-data/profile/Desktop. Installed beta15 untouched.
First click before maximizing did not start; second visible click started processing.

The actual GUI source preparation differs from the earlier core test:
- preferred_container Auto picks Opus audio rather than AAC.
- H264/Opus source is merged into MKV and verified before queueing.
- Primary strict decode failed with corrupt decoded frame (-1094995529).
- Complete portable decode passed; source was then queued for MP4 export.
- Additional normal decodes of identical MKV passed2/2; stream-copy MP4 passed2/2.
These results disprove treating engine8.1.2 or container choice alone as an
established complete fix for the intermittent decoder failure.

MP4 Auto currently treats Opus as incompatible and re-encodes both video and audio:
libx264 8Mbps, presetfast,2threads; AAC192kbps. This increases time and file size.
It is an observed pre-existing export behavior, not a new fix in this task.
No validation has been bypassed. Final live GUI outcome is still pending.

Additional source-parent + frozen-v4-worker tests:
- Big Buck Bunny aqz-KE-bpKQ: PASS,1080p60 H264/AAC MP4,634.624354s,
  38074frames,268488485bytes,174.47s total.
- Spring WhWc3b3KhnY: requested1080-height rejected because source is1920x804.
  At native804p: PASS,H264/AAC MP4,24fps,464.166667s,11138frames,83689238bytes,
  45.06s total. No upscale or silent lower-quality substitution.
Private logs are in evidence/gui-v4, evidence/v4-multi-video and evidence/v4-spring-native.

## Final live GUI outcome: FAILED

Observed on screen: "Islem tamamlanamadi. Kaynak su anda kullanilamiyor olabilir."
Queue state failed; completed[] empty; no output in isolated Desktop.
Encoding succeeded (ffmpeg_exit0), but EditRenderer final verification failed:
error "Output full decode failed", decode_exit3199971767 (signed -1094995529).
Render/validation report duration935.341s. Rejected temporary output was
1085355629bytes,1920x1080 H264/AAC,31643frames,1060.777s according to ffprobe.
The renderer deleted its failed partial output; it cannot be independently
redecoded now without another render. No output completeness acceptance is claimed.

Exact final stderr: "Reference 2 >= 2"; "error while decoding MB 88 44,
bytestream 5828"; "corrupt decoded frame"; "Invalid data found when processing input".

Specific integration gap: edit_engine.py lines235-239 runs its own
ffmpeg -v error -xerror -i <partial> -f null - validation. It does not use the
new web.media.decode_download helper. The GUI H264/Opus -> MP4 export necessarily
reached this renderer path; earlier H264/AAC direct remux tests did not.
This identifies the missed code path, not the underlying intermittent decoder
cause. Extending retry alone has not been demonstrated sufficient: earlier
portable decode also failed on unchanged source bytes in v3.

v4 acceptance-summary.json is now REJECTED_LIVE_GUI_ACCEPTANCE, and NOT-ACCEPTED.txt
plus README warn against treating it as a finished fix. A new engine version
alone is insufficient. No code change was made in this expanded acceptance turn.

Installed beta15 EXE and legacy preference hashes are unchanged. User's other
applications were not manipulated. v4 remains open displaying the failure.
Private final reports/logs: evidence/gui-v4/queue-final.json,
4d225da5629c4ddbafef3d1725346b7f.json and matching .decode.stderr.log.
