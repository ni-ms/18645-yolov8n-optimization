# Editable copy of the team video slides

For recording, use the [revised deck](../../resources/project4/team_video.pptx) and [matching script](../../report/project4_final/video_script.md). The conversion record below describes the earlier copy.

5 December 2026, America/Los_Angeles. Conversion only; scientific claims and submission status are not revised.

The user supplied a thirteen-slide PowerPoint in which each slide was one full-slide JPEG, and requested editable text, charts and other elements. The matching local teammate PDF has OCR text positions but no vector drawings; it supplies wording and placement, not original chart data. The source attachment and teammate PDF were preserved.

## Result

- [Editable PowerPoint](../../../../../../.bb/thread-storage/thr_5pkxr3sgna/deck_rebuild/output/YOLOv8n-editable.pptx): thirteen slides, eight native charts with embedded Excel data and source notes, two native tables, editable text and the shared-sums diagram.
- [Reconstruction source](../../../../../../.bb/thread-storage/thr_5pkxr3sgna/deck_rebuild/rebuild.py), [source/output hashes and complete chart values](../../../../../../.bb/thread-storage/thr_5pkxr3sgna/deck_rebuild/reconstruction.json), [package/data checks](../../../../../../.bb/thread-storage/thr_5pkxr3sgna/deck_rebuild/verification.json).
- The user explicitly authorized approximate reconstruction of unlabelled line-chart points on slides 11–12. The charts, embedded workbooks and notes disclose this. Printed chart values were retained; slide 12's printed 26.4 remains separate from slide 11's approximate corresponding point.
- The supplied code exhibit on slide 3 remains a picture. It was not transcribed, compiled, disassembled or analyzed as part of this conversion. No target kernel was run.
- The typography, some chart spacing and alignment differ from the source. Narrative text and supplementary callouts are separate editable text boxes and do not automatically refresh when chart data changes.

## Verification and limits

Implemented a standards-based OOXML conversion after the online artifact editor returned a non-retryable preparation failure and the local Artifact Tool runtime was unavailable. No substitute PowerPoint generation library was installed. Used PyMuPDF 1.26.6 for the matching PDF's OCR text coordinates; used the original PPTX's package/layout as the base.

The final file parses as XML and passes the presentation package integrity checker. All eight chart caches were compared against their corresponding embedded workbook cells, including category/series order and values; every workbook contains a source note. The deck contains eight chart objects, two native tables and exactly one picture. Thirteen slides were rendered through LibreOffice, inspected and repaired for missing text/tables and overlapping chart labels. A native PowerPoint UI verification was attempted but could not open the file through the available UI automation; it is not claimed as passed.

This is a separate editable review copy, not a replacement for the milestone resource deck. No existing `resources/` export, primary report source, frozen run, checksum sidecar, completion record or scientific/adoption state changed. Resource refresh was not run because the existing hand-in source/export package was not revised. The Step 152 scientific/wording fixes remain separate work.

**Requirement affected:** Project 4 team video; R3 presentation preparation. **Next action:** open the editable copy in PowerPoint, select a chart and use Edit Data; review the approximate points and apply the already-recorded technical wording fixes before recording or submitting.
