onnxruntime-web 1.21.1 (MIT). Source: https://www.npmjs.com/package/onnxruntime-web
Files: ort.webgpu.min.js, ort-wasm-simd-threaded.jsep.mjs,
ort-wasm-simd-threaded.jsep.wasm (WebGPU + wasm backend).
These are fetched the first time AI upscale is turned on, then cached by the
service worker in the durable "upscale-assets-v1" cache (not the app-shell
CORE list, so a first install stays small).
