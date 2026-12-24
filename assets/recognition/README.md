# Recognition assets

This directory is for recognition-only assets and their metadata.

Conventions:

- `tabs/`   activity tab icons/templates
- `pages/`  page fingerprints
- `buttons/`  confirm/close buttons
- `quality/`  soul-quality frame samples
- `rois.json` optional ROI overrides; runtime defaults live in
  `config.yaml` under `recognition`.

Current activity-tab template:

```text
assets/recognition/tabs/winter_market.png
```

It is registered in `automation.anchors.winter_market_tab`; the legacy copy in
`assets/anchors/` remains until existing installations migrate.

Runtime recognition settings:

```yaml
recognition:
  quality_y: [986, 1262, 1537, 1813]
  quality_frame_x: [390, 450]
  quality_button_x: [1000, 1200]
  no_spirit_keywords: ["灵元不足", "不足"]
  reward_keywords: ["恭喜", "确认"]
  failure_dir: logs/failures
  failure_keep: 100
```
