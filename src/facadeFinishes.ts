import * as THREE from 'three';

export const facadeFinishes: { plaster?: THREE.Texture; masks?: THREE.Texture; shops?: THREE.Texture; signs?: THREE.Texture; tags?: THREE.Texture } = {};
let loading = false, retryAt = 0;
let shopRetry = 0, tagRetry = 0;
export const shopReady = { value: 0 };
export const shopTexture: { value: THREE.Texture | null } = { value: null };

// The words a shop's fascia can carry, one row each of the sign mask.
// The shaders read row `n` of SIGN_WORDS.length.
export const SIGN_WORDS = ['KNIHKUPECTVÍ', 'PEKAŘSTVÍ', 'KVĚTINY', 'KERAMIKA', 'KAVÁRNA', 'RESTAURACE', 'BAR', 'PIVNICE',
  'BISTRO', 'ZMRZLINA', 'LÉKÁRNA', 'DROGERIE', 'BANKA', 'SMĚNÁRNA', 'MÓDA', 'OBUV', 'POTRAVINY', 'ŘEZNICTVÍ', 'SUVENÝRY',
  'KADEŘNICTVÍ', 'KOSMETIKA', 'ŠPERKY', 'CUKRÁRNA', 'PAPÍRNICTVÍ', 'VINOTÉKA', 'OPTIKA', 'TRAFIKA', 'GALERIE',
  'STAROŽITNOSTI', 'HRAČKY', 'ELEKTRO', 'MASÁŽE', 'OVOCE A ZELENINA', 'ZAHRADNICTVÍ', 'MOBILY', 'REALITY', 'PRONAJMU', 'SPORT'];
export const FLOWER_BUCKETS = SIGN_WORDS.indexOf('KVĚTINY'), PRODUCE_CRATES = SIGN_WORDS.indexOf('OVOCE A ZELENINA');
// A sign's lettering value (streetFacade.ts): its word, plus its own sign's slot in
// shopSigns.ts's atlas times this (none: 0).
export const SIGN_SLOT_STEP = 64;
// Reading order of the two-column shop atlas (shop-displays.webp, five sheets of four), and
// the fascia for an inferred shop. PRONAJMU is an empty unit being done up (EMPTY_STOCK).
export const STOCK_SIGNS = ['KNIHKUPECTVÍ', 'PEKAŘSTVÍ', 'KVĚTINY', 'KERAMIKA', 'KAVÁRNA', 'VINOTÉKA', 'MÓDA', 'LÉKÁRNA',
  'MOBILY', 'REALITY', 'KADEŘNICTVÍ', 'POTRAVINY', 'KOSMETIKA', 'ELEKTRO', 'PRONAJMU', 'OPTIKA',
  'OBUV', 'ŘEZNICTVÍ', 'ŠPERKY', 'SPORT'].map(word => SIGN_WORDS.indexOf(word));
export const EMPTY_STOCK = 14;
export const SHOP_ROWS = STOCK_SIGNS.length / 2;
// Width and height in metres of one photographed section of shelving.
export const STOCK_METRES = 2.2;
// Continue the shelves across a wider room without stretching the items or
// exposing the cut edges of the photograph.
export const STOCK_GLSL = `
vec3 shopStock(sampler2D atlas, float slot, vec2 st, float lod) {
  vec2 tile = vec2(mod(slot, 2.), ${SHOP_ROWS - 1}. - floor(slot * .5));
  vec2 section = vec2(1. - abs(mod(st.x, 2.) - 1.), st.y);
  vec2 uv = (tile + clamp(section, .012, .988)) / vec2(2., ${SHOP_ROWS}.);
  return textureLod(atlas, uv, lod).rgb;
}`;
// The two displays fit in the same footprint, including the flowers' spreading heads.
export const DISPLAY_HALF_WIDTH = .46, DISPLAY_DEPTH = .46;
// All shop fascias share this little mask; the wall material supplies the paint and lighting.
function shopLetters() {
  const canvas = document.createElement('canvas');
  canvas.width = 512; canvas.height = SIGN_WORDS.length * 64;
  const g = canvas.getContext('2d')!;
  g.fillStyle = '#000'; g.fillRect(0, 0, canvas.width, canvas.height);
  g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle';
  for (const [i, title] of SIGN_WORDS.entries()) {
    g.font = i % 2 ? 'bold 44px sans-serif' : 'bold 46px Georgia, serif';
    g.fillText(title, 256, i * 64 + 34, 402);
  }
  const map = new THREE.CanvasTexture(canvas);
  map.anisotropy = 4;
  return map;
}

// Publish the pair atomically. In particular the first WebGPU wall must bind
// the finished masks, not compile its material against an undecoded image.
export function loadFacadeFinishes() {
  if (!facadeFinishes.shops && performance.now() >= shopRetry) {
    shopRetry = Infinity;
    new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'shop-displays.webp', map => {
      map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 4;
      facadeFinishes.shops = shopTexture.value = map; shopReady.value = 1;
    }, undefined, () => { shopRetry = performance.now() + 60000; });
  }
  // Graffiti (street-tags.webp): 8 × 4 tags, then 3 × 2 throw-ups' outlines and, below them, their fills.
  if (!facadeFinishes.tags && performance.now() >= tagRetry) {
    tagRetry = Infinity;
    new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'street-tags.webp', map => {
      map.colorSpace = THREE.NoColorSpace; map.flipY = false; map.anisotropy = 4; map.needsUpdate = true;
      facadeFinishes.tags = map;
    }, undefined, () => { tagRetry = performance.now() + 60000; });
  }
  if (loading || facadeFinishes.masks || performance.now() < retryAt) return;
  loading = true;
  facadeFinishes.signs ??= shopLetters();
  const loader = new THREE.TextureLoader(), base = import.meta.env.BASE_URL;
  void Promise.allSettled([loader.loadAsync(base + 'street-plaster.webp'), loader.loadAsync(base + 'street-facade-masks.webp')]).then(results => {
    const [plaster, masks] = results;
    if (plaster.status === 'rejected' || masks.status === 'rejected') {
      for (const r of results) if (r.status === 'fulfilled') r.value.dispose();
      retryAt = performance.now() + 60000; return;
    }
    plaster.value.wrapS = plaster.value.wrapT = THREE.RepeatWrapping; plaster.value.anisotropy = 4;
    masks.value.flipY = false; masks.value.anisotropy = 4;
    for (const t of [plaster.value, masks.value]) { t.colorSpace = THREE.NoColorSpace; t.needsUpdate = true; }
    facadeFinishes.plaster = plaster.value; facadeFinishes.masks = masks.value;
  }).finally(() => { loading = false; });
}
