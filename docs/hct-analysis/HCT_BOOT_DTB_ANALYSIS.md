# Embedded boot DTB inventory

- Boot header: v2, page 4096 bytes.
- Kernel component: `32983552` bytes, SHA-256 `ec05b21888a263b15c2b8d69fe49ece10875b8aebc327e7c1af598e50de2a97f`.
- Embedded DTB offset: `34283520`.
- Embedded/declaration size: `317295` / `317468` bytes.
- SHA-256: `63abcef9bd87d4cdcc787a11ded91cdafb4736cf826294cb67cac117dbfbc261`.
- Parsed nodes/properties: **2149 / 9616**.

## Hardware-relevant nodes

| Path | Compatible/status/model |
|---|---|
| `/soc/qcom,gpupcc@5990000` | `{"compatible": ["qcom,gpucc-trinket", "syscon"]}` |
| `/soc/qcom,cc-debug` | `{"compatible": "qcom,debugcc-trinket"}` |
| `/soc/qcom,msm_fastrpc` | `{"compatible": "qcom,msm-fastrpc-compute"}` |
| `/soc/ipa_smmu_wlan` | `{"compatible": "qcom,ipa-smmu-wlan-cb"}` |
| `/soc/qcom,qup_uart@0x4a8c000` | `{"compatible": "qcom,msm-geni-serial-hs", "status": "disabled"}` |
| `/soc/qcom,qup_uart@0x4a90000` | `{"compatible": "qcom,msm-geni-console", "status": "ok"}` |
| `/soc/qcom,qup_uart@0x4c80000` | `{"compatible": "qcom,msm-geni-serial-hs", "status": "ok"}` |
| `/soc/qcom,qup_uart@0x4a88000` | `{"compatible": "qcom,msm-geni-serial-hs", "status": "disabled"}` |
| `/soc/qcom,qup_uart@0x4c90000` | `{"compatible": "qcom,msm-geni-serial-hs", "status": "ok"}` |
| `/soc/qcom,qup_uar@0x04a80000` | `{"compatible": "qcom,msm-geni-serial-hs", "status": "ok"}` |
| `/soc/qcom,gdsc@141a004` | `{"compatible": "qcom,gdsc", "status": "ok"}` |
| `/soc/qcom,gdsc@5f03000` | `{"compatible": "qcom,gdsc", "status": "ok"}` |
| `/soc/qcom,gdsc@599106c` | `{"compatible": "qcom,gdsc", "status": "ok"}` |
| `/soc/qcom,gdsc@599100c` | `{"compatible": "qcom,gdsc", "status": "ok"}` |
| `/soc/ssusb@4e00000` | `{"compatible": "qcom,dwc-usb3-msm"}` |
| `/soc/ssusb@4e00000/dwc3@4e00000` | `{"compatible": "snps,dwc3"}` |
| `/soc/ssusb@4e00000/qcom,usbbam@0x04f04000` | `{"compatible": "qcom,usb-bam-msm"}` |
| `/soc/ssusb@4e00000/qcom,usbbam@0x04f04000/qcom,pipe0` | `{"label": "ssusb-qdss-in-0"}` |
| `/soc/qusb@1613000` | `{"compatible": "qcom,qusb2phy"}` |
| `/soc/ssphy@1615000` | `{"compatible": "qcom,usb-ssphy-qmp-usb3-or-dp"}` |
| `/soc/usb_nop_phy` | `{"compatible": "usb-nop-xceiv"}` |
| `/soc/usb_audio_qmi_dev` | `{"compatible": "qcom,usb-audio-qmi-dev"}` |
| `/soc/qcom,msm-cam@5c00000` | `{"compatible": "qcom,msm-cam", "status": "ok"}` |
| `/soc/kgsl-smmu@0x59a0000` | `{"compatible": "qcom,qsmmu-v500", "status": "okay"}` |
| `/soc/kgsl-smmu@0x59a0000/gfx_0_tbu@0x59c5000` | `{"compatible": "qcom,qsmmuv500-tbu"}` |
| `/soc/kgsl_iommu_test_device` | `{"compatible": "iommu-debug-test"}` |
| `/soc/csr@8001000` | `{"compatible": "qcom,coresight-csr"}` |
| `/soc/funnel@8944000` | `{"compatible": "arm,primecell"}` |
| `/soc/tpdm@8940000` | `{"compatible": "arm,primecell"}` |
| `/soc/audio_etm0` | `{"compatible": "qcom,coresight-remote-etm"}` |
| `/soc/cti@8941000` | `{"compatible": "arm,primecell"}` |
| `/soc/qcom,kgsl-hyp` | `{"compatible": "qcom,pil-tz-generic"}` |
| `/soc/qcom,kgsl-busmon` | `{"compatible": "qcom,kgsl-busmon", "label": "kgsl-busmon"}` |
| `/soc/gpu-bw-tbl` | `{"compatible": "operating-points-v2"}` |
| `/soc/qcom,gpubw` | `{"compatible": "qcom,devbw"}` |
| `/soc/qcom,kgsl-3d0@5900000` | `{"compatible": ["qcom,kgsl-3d0", "qcom,kgsl-3d"], "label": "kgsl-3d0", "status": "ok"}` |
| `/soc/qcom,kgsl-3d0@5900000/qcom,gpu-mempools` | `{"compatible": "qcom,gpu-mempools"}` |
| `/soc/qcom,kgsl-3d0@5900000/qcom,gpu-pwrlevels` | `{"compatible": "qcom,gpu-pwrlevels"}` |
| `/soc/qcom,kgsl-iommu@59a0000` | `{"compatible": "qcom,kgsl-smmu-v2"}` |
| `/soc/qcom,kgsl-iommu@59a0000/gfx3d_user` | `{"compatible": "qcom,smmu-kgsl-cb", "label": "gfx3d_user"}` |
| `/soc/qcom,kgsl-iommu@59a0000/gfx3d_secure` | `{"compatible": "qcom,smmu-kgsl-cb", "label": "gfx3d_secure"}` |
| `/soc/ad-hoc-bus` | `{"compatible": "qcom,msm-bus-device"}` |
| `/soc/ad-hoc-bus/fab-gpu_vert` | `{"label": "fab-gpu_vert"}` |
| `/soc/ad-hoc-bus/mas-gpu-cdsp-bimc` | `{"label": "mas-gpu-cdsp-bimc"}` |
| `/soc/ad-hoc-bus/mas-xm-usb3-0` | `{"label": "mas-xm-usb3-0"}` |
| `/soc/ad-hoc-bus/mas-qnm-gpu-qos` | `{"label": "mas-qnm-gpu-qos"}` |
| `/soc/ad-hoc-bus/mas-qnm-gpu` | `{"label": "mas-qnm-gpu"}` |
| `/soc/ad-hoc-bus/slv-qhs-display-throttle-cfg` | `{"label": "slv-qhs-display-throttle-cfg"}` |
| `/soc/ad-hoc-bus/slv-qhs-gpu-cfg` | `{"label": "slv-qhs-gpu-cfg"}` |
| `/soc/ad-hoc-bus/slv-qhs-usb3` | `{"label": "slv-qhs-usb3"}` |
| `/soc/ad-hoc-bus/slv-gpu-cdsp-bimc` | `{"label": "slv-gpu-cdsp-bimc"}` |
| `/soc/qcom,mdss_dsi_pll@5e94400` | `{"compatible": "qcom,mdss_dsi_pll_14nm", "label": "MDSS DSI 0 PLL"}` |
| `/soc/qcom,mdss_dp_pll@1616000` | `{"compatible": "qcom,mdss_dp_pll_14nm", "label": "MDSS DP PLL", "status": "disabled"}` |
| `/soc/qcom,mdss_mdp@5e00000` | `{"compatible": "qcom,sde-kms"}` |
| `/soc/qcom,mdss_mdp@5e00000/qcom,smmu_sde_sec_cb` | `{"compatible": "qcom,smmu_sde_sec"}` |
| `/soc/qcom,mdss_rotator@5e00000` | `{"compatible": "qcom,sde_rotator"}` |
| `/soc/qcom,mdss_rotator@5e00000/qcom,smmu_rot_unsec_cb` | `{"compatible": "qcom,smmu_sde_rot_unsec"}` |
| `/soc/qcom,mdss_rotator@5e00000/qcom,smmu_rot_sec_cb` | `{"compatible": "qcom,smmu_sde_rot_sec"}` |
| `/soc/qcom,mdss_dsi_ctrl0@5e94000` | `{"compatible": "qcom,dsi-ctrl-hw-v2.3", "label": "dsi-ctrl-0"}` |
| `/soc/qcom,mdss_dsi_phy0@5e94400` | `{"compatible": "qcom,dsi-phy-v2.0", "label": "dsi-phy-0"}` |
| `/soc/qcom,msm-ext-disp/qcom,msm-ext-disp-audio-codec-rx` | `{"compatible": "qcom,msm-ext-disp-audio-codec-rx"}` |
| `/soc/qcom,dp_display@0` | `{"compatible": "qcom,dp-display", "status": "disabled"}` |
| `/soc/qcom,msm-dai-q6/qcom,msm-dai-q6-usb-audio-rx` | `{"compatible": "qcom,msm-dai-q6-dev"}` |
| `/soc/qcom,msm-dai-q6/qcom,msm-dai-q6-usb-audio-tx` | `{"compatible": "qcom,msm-dai-q6-dev"}` |
| `/soc/qcom,msm-audio-apr` | `{"compatible": "qcom,msm-audio-apr"}` |
| `/soc/qcom,msm-audio-apr/qcom,msm-audio-ion` | `{"compatible": "qcom,msm-audio-ion"}` |
| `/soc/qcom,msm-audio-apr/qcom,q6core-audio` | `{"compatible": "qcom,q6core-audio"}` |
| `/soc/qcom,msm-audio-apr/qcom,q6core-audio/bolero-cdc` | `{"compatible": "qcom,bolero-codec"}` |
| `/soc/qcom,msm-audio-apr/qcom,q6core-audio/sound` | `{"compatible": "qcom,sm6150-asoc-snd"}` |
| `/soc/qcom,icnss@C800000` | `{"compatible": "qcom,icnss"}` |
| `/reserved-memory/wlan_msa_region@53300000` | `{"compatible": "removed-dma-pool"}` |
| `/reserved-memory/gpu_region@57115000` | `{"compatible": "removed-dma-pool"}` |
| `/reserved-memory/secure_display_region` | `{"compatible": "shared-dma-pool"}` |

This proves that the LF2 boot image contains a usable DTB. It does not by itself identify the exact QLED panel/touch revision or prove that the LF2 package matches the live unit.

## DTBO overlay evidence

The DTBO image contains **1** overlay entry. Hardware-relevant declarations include:

| Path | Compatible/label |
|---|---|
| `/fragment@3/__overlay__/qcom,dsi-display@0` | `{"label": "dsi_td4330_truly_vid_display"}` |
| `/fragment@3/__overlay__/qcom,dsi-display` | `{"compatible": "qcom,dsi-display"}` |
| `/fragment@9/__overlay__/mtc-init` | `{"compatible": "mtc,init", "status": "okay"}` |
| `/fragment@21/__overlay__/goodix@14` | `{"compatible": "goodix,gt9xx"}` |
| `/fragment@21/__overlay__/focaltech@38` | `{"compatible": "focaltech,fts"}` |
| `/fragment@21/__overlay__/himax_ts@48` | `{"compatible": "himax,hxcommon"}` |
| `/fragment@21/__overlay__/jadard@68` | `{"compatible": "jadard,jdcommon"}` |
| `/fragment@21/__overlay__/jadard_ts@68` | `{"compatible": "jadard_ts,jdcommon"}` |

The overlay selects `dsi_td4330_truly_vid_display` and supplies an `mtc,init` node with LCD/backlight/camera GPIO data. It also contains alternative Goodix, FocalTech, Himax and Jadard touch-controller nodes on the shared touch bus. The DTBO therefore carries the QLED/display-specific hardware layer and must be preserved until the live panel/touch variant is confirmed.
