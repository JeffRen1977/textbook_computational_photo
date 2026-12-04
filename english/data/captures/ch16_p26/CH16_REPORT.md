# Chapter 16 Qualcomm p26 Real-Device Camera2 Report

- **Device:** `Amazon` `AEOTS` (`p26`), Android `16` (API `36`)
- **Qualcomm SoC:** `Snapdragon VIENNA` (`soc_id=669`), GPU `Adreno622v1`
- **Public Qualcomm libs:** `libqti-perfd-client.so, libadsprpc.so, libcdsprpc.so, libsdsprpc.so, libfastcvopt.so, libOpenCL.so`
- **Camera2 Contract:** Camera `0`, `LEVEL_3`, `SENSOR_INFO_TIMESTAMP_SOURCE = REALTIME (1)`

## Key Measured Results
1. **16A Stream Matrix:** `9 / 10` combinations configured (`median open = 22.52 ms`, `config = 55.71 ms`, `close = 959.28 ms`); `S10` (5 simultaneous streams: `3×YUV + RAW + JPEG`) rejected with `onConfigureFailed`.
2. **16B Multi-Stream Async Arrival (`RAW 4096×3072 + YUV 1280×720 + JPEG 3840×2160`):**
   - Medians vs. SOF: `PARTIAL_1 = -59.52 ms`, `STARTED = +27.58 ms`, `YUV = +60.48 ms`, `RAW = +97.9 ms`, `JPEG = +155.44 ms`, `TotalCaptureResult = +161.04 ms`.
   - `TotalCaptureResult` arrived **before** JPEG on Frame 0 and **after** JPEG on Frames 1–14.
   - Median callback CPU copy times: RAW `38.7 ms` (> 33.3 ms 30 fps frame period), YUV 720p `5.78 ms`, JPEG 4K `2.35 ms`.
3. **16C YUV Stride, Zero-Copy `HardwareBuffer`, and `maxImages=3` Exhaustion:**
   - 4K YUV (`3840×2160`): `HardwareBuffer` **`0.0385 ms`** vs. bulk copy **`9.57 ms`** vs. stride-packed copy **`17.62 ms`** (**`457.1×`** faster).
   - Holding 3 unclosed images with `maxImages=3` triggered real `IllegalStateException: maxImages (3) has already been acquired, call #close before acquiring more.`, cleanly released in `finally`.
4. **16D Computational Photography `captureBurst()` & Spectra ISP Latency:**
   - 3-frame HDR bracket (`2.5 / 10.0 / 40.0 ms`, `ISO 100`): exact actual = requested exposure, total SOF span **`35.93 ms`**.
   - 8-frame MFNR RAW burst (`15 ms`, `ISO 800`, `4096×3072`): zero drops, exact **`33.32 ms`** inter-frame spacing (`30.01 fps`), total span **`233.24 ms`**, median SOF-to-RAW **`62.58 ms`**.
   - Spectra ISP `NR×Edge`: `OFF` (`57.9 / 145.0 ms`), `FAST` (`57.7 / 150.6 ms`), `HIGH_QUALITY` (`59.5 / 150.6 ms`) for YUV / JPEG.
