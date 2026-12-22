import * as THREE from 'three';

let stone: THREE.Texture | undefined, concrete: THREE.Texture | undefined, courses: THREE.Texture | undefined;

export function sandstoneMap() {
  return stone ??= wallMap('charles-sandstone.webp');
}

export function concreteMap() {
  return concrete ??= wallMap('retaining-concrete.webp');
}

// Use the bridge ashlar without its top course on the sides of stepped
// quays. Both dimensions can then repeat in metres across a sloping cut.
export function masonryMap() {
  return courses ??= wallMap('charles-sandstone.webp', true);
}

function wallMap(file: 'charles-sandstone.webp' | 'retaining-concrete.webp', repeat = false) {
  const stone = file === 'charles-sandstone.webp';
  const atlas = stone && !repeat;
  const initial = document.createElement('canvas');
  // Keep the allocation the same size through the first GPU upload. Some
  // WebGPU backends retain a one-pixel allocation when only the image changes.
  initial.width = 1024; initial.height = atlas ? 1024 : 768;
  const ctx = initial.getContext('2d')!;
  ctx.fillStyle = stone ? '#8e8b84' : '#999790';
  ctx.fillRect(0, 0, initial.width, initial.height);
  const texture: THREE.Texture = new THREE.Texture(initial);
  texture.needsUpdate = true;
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = THREE.RepeatWrapping;
  if (!atlas) texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = 4;
  new THREE.ImageLoader().load(import.meta.env.BASE_URL + file, image => {
    if (!repeat) ctx.drawImage(image, 0, 0);
    if (stone) {
      // For five-metre city walls continue the ashlar below the bridge
      // courses. Start and end on bed joints and stagger each repeat.
      // Keep (0,0) neutral for parts of the bridge slab outside the wall.
      const start = atlas ? 431 : 0, height = atlas ? 171 : 192;
      for (let i = 0; i < (atlas ? 3 : 4); i++) {
        const shift = (i + 1) * 247;
        for (const x of [shift - 1024, shift])
          ctx.drawImage(image, 0, 239, 1024, 192, x, start + i * height, 1024, height);
      }
      if (atlas) ctx.drawImage(image, 0, 431, 1024, 54, 0, 944, 1024, 54);
    }
    texture.needsUpdate = true;
  });
  return texture;
}
