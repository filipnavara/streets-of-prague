// Street models and the offline riding clips share these supports. Metres
// from the centre of the vehicle, X forward, Y up, Z out to the right.
export const PEG = { x: .015, y: .325, z: .225, radius: .019, pitch: -.33 };
export const PEDAL = { x: -.03, y: .30, z: .135, crank: .17, halfHeight: .01 };

// The heel comes up as the pedal travels back and up. Keep the platform
// parallel to the shoe, easing towards level on the forward stroke.
export function pedalPitch(angle: number, bracing = 0) {
  const forward = Math.cos(angle);
  return -.27 + .205*forward - .125*Math.sin(angle) - bracing*(.22-.09*forward);
}
