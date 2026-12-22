// Chrome's switches for drawing the game on the GPU from a script (scene.mjs, bench.mjs,
// the browser checks). ANGLE's backend is the platform's own: Metal on a Mac, Direct3D 11
// on Windows, the default elsewhere. `--use-angle=metal` on Windows has no backend to use,
// and Chrome quietly drew everything in software instead: a second a frame and a page that
// crashed under the city (November 2026).
export const ANGLE = process.platform === 'darwin' ? 'metal' : process.platform === 'win32' ? 'd3d11' : null;
// On a machine with two GPUs Chrome gives WebGPU only the one driving the screen, whatever
// powerPreference asks. SOP_GPU=high moves its whole GPU process to the other one (on the
// Windows box, the Arc A380 instead of the Ryzen's iGPU: 48 fps against 14-16 on the Moving
// Day van drive, December 2026); SOP_GPU=low the other way. Unset, Chrome picks.
export const GPU = process.env.SOP_GPU || null;
const pick = { high: ['--force_high_performance_gpu'], low: ['--force_low_power_gpu'] };
if (GPU && !pick[GPU]) throw new Error(`SOP_GPU=${GPU}: expected high or low`);
export const gpuFlags = (angle = ANGLE, gpu = GPU) => [...(angle ? [`--use-angle=${angle}`] : []), '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-webgpu', ...gpu ? pick[gpu] : []];
