import { setRootBark } from '../map/treeRoots.ts';
// The trees seen from the street (map/streetTree.ts) in TSL: bark on the trunk and boughs,
// and on the cards a spray of leaves in the tree's own colour, turning in autumn as the
// crowns seen from above do, then falling card by card to leave bare twigs. The tree pool
// (../trees.ts) makes the meshes; this is their material.

/* eslint-disable @typescript-eslint/no-explicit-any */
import * as THREE from 'three';
import { MeshLambertNodeMaterial } from 'three/webgpu';
import {
  Fn, If, Discard, float, vec2, vec3, vec4, attribute, texture, uv, positionGeometry, positionLocal, positionWorld, normalViewGeometry, diffuseColor,
  floor, fract, dot, mix, smoothstep, step, length, min, max, pow, clamp, normalize, select, cameraViewMatrix, cameraPosition, sin, uniform, renderGroup,
} from 'three/tsl';
import { BARE, SEASON, TREE_SWAY, SUN_DIR, SUN_LIGHT, LEAF_LIGHT, LEAF_VARY } from '../shading.ts';
import { BIRCH_YEAR, STEM } from '../map/vegetation.ts';
import { CROWN_FOOT, TREE_FROM, CANOPY, BOUGH, FLORET } from '../map/streetTree.ts';
import { setStreetTreeMaterial } from '../trees.ts';
import { lampLit } from './lamps.ts';
import { instanceMatrix, shareInstances, outlineAt, crownBase } from './trees.ts';
import { type N, follow, followVec, followColor, uWet, uSnow } from './common.ts';

const uBare = follow(BARE), uSeason = followVec(SEASON), uSway: N = followVec(TREE_SWAY);
const part: N = attribute('part', 'vec4'), yearly: N = attribute('yearly', 'float');
const branchAnchor: N = attribute('branchAnchor', 'vec3');

// The pictures arrive after the first frames: plain stand-ins keep the bindings' types.
const blank = (rgba: number[]) => {
  const t = new THREE.DataTexture(new Uint8Array(rgba), 1, 1);
  t.colorSpace = THREE.SRGBColorSpace;
  t.needsUpdate = true;
  return t;
};
export const sprays: N = texture(blank([120, 120, 120, 0]));
const bark: N = texture(blank([96, 88, 76, 255]));
// Whether both pictures are in (the pool draws the top-down trees until then).
export const STREET_TREES_READY = { value: false };
let asked = false;
export function loadStreetTrees() {
  if (asked) return;
  asked = true;
  const loader = new THREE.TextureLoader();
  let left = 2;
  const done = () => { if (--left === 0) STREET_TREES_READY.value = true; };
  loader.load('street-trees.webp', (t) => {
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4;
    sprays.value = t;
    done();
  });
  loader.load('bark.webp', (t) => {
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.MirroredRepeatWrapping;
    t.anisotropy = 4;
    bark.value = t;
    setRootBark(t);
    done();
  });
}

// `yearly` as in webgpu/trees.ts: the tree's own timing, whether it changes at all, and how
// far below the crown the ground is.
const year: N = yearly.mod(STEM.span), own: N = fract(year);
const birch: N = year.equal(BIRCH_YEAR);
const changes: N = float(1).sub(step(0.995, year).mul(step(year, 1.5)));
const stem: N = floor(yearly.div(STEM.span)).mul(STEM.step);
const bareTree = (): N => clamp(uBare.mul(1.6).sub(own.mul(0.6)), 0, 1).mul(changes);

// The crown takes the outline the top-down crown has; the lower trunk reaches the ground.
// A card's leaves are on it until the tree has shed this far (each card its own number).
const leafy = (): N => step(bareTree(), part.z.mul(0.96).add(0.02));
// A spray laid over a crown seen from above shows nothing once its leaves are gone: it is
// folded to a point here, so that a bare wood draws none of them (thrown away pixel by
// pixel instead, a November wood from above cost 3 ms a frame more for nothing to see).
const folded = (): N => select(part.y.lessThan(CANOPY + 0.5).and(part.y.greaterThan(BOUGH + 0.5)), leafy(), float(1));
// The crown is made in a tall frame (map/streetTree.ts) and fitted to each tree: what lies
// below TREE_FROM is drawn out or in so that its foot comes to the tree's own crown base
// (crownBase: a sixth of the tree's height, never under 2.2 m). The lower trunk then runs
// from the ground to there.
const fitted = (y: N): N => {
  const k: N = float(TREE_FROM).sub(crownBase(stem)).div(TREE_FROM - CROWN_FOOT);
  return select(y.lessThan(TREE_FROM), float(TREE_FROM).sub(float(TREE_FROM).sub(y).mul(k)), y);
};
const shaped = (): N => {
  const flower: N = part.x.equal(FLORET);
  const visible: N = select(flower, step(2, year).mul(step(part.z, uSeason.y)), folded());
  const p: N = positionGeometry.mul(visible);
  const tree: N = part.y.greaterThan(-1.5); // (the street tree itself: not a spray laid over a crown, a shrub's or a conifer's bough)
  // Fit a whole spray at its attachment, rather than fitting its four corners
  // separately: their interpolated stem otherwise drifts off the wooden branch.
  const spray: N = tree.and(part.x.lessThan(0.5));
  const root: N = select(spray, branchAnchor, p);
  const wide: N = mix(1, outlineAt(root), smoothstep(0.15, 0.5, length(root.xz)));
  const rise: N = select(root.y.lessThan(TREE_FROM), float(TREE_FROM).sub(crownBase(stem)).div(TREE_FROM - CROWN_FOOT), 1);
  // The spray itself keeps its own shape, whatever the fit does to where it is attached: a
  // low tree with a wide crown has almost no room between its crown base and TREE_FROM, and
  // sprays squeezed as their stems are lay flat there, half the crown's leaves in one sheet.
  const crownY: N = fitted(root.y).add(p.y.sub(root.y).mul(clamp(rise, 0.6, 1.1)));
  // Sink just the bottom ring far enough to meet the downhill side
  // of a bank. Keep the rest of the stem and its fork at survey height.
  const burial: N = select(part.y.equal(0), .09, STEM.under);
  const y: N = select(part.y.greaterThanEqual(0), mix(stem.negate().sub(burial), fitted(float(CROWN_FOOT)), part.y), select(tree, crownY, p.y));
  // The wind: boughs and sprays lean with it and swing back, more the further out from the
  // trunk they are, in gusts that cross the street from tree to tree; each spray of leaves
  // also flutters on its own. (The trunk stands still: it is at the middle.)
  const at: N = instanceMatrix().mul(vec4(0, 0, 0, 1)).xz;
  const gust: N = uSway.x.mul(0.9).sub(dot(at, uSway.zw).mul(0.11));
  // The attachment sways with the wood; only the free end flutters independently.
  const swing: N = sin(gust).add(sin(gust.mul(2.3)).mul(0.5)).add(0.4);
  const reach: N = min(length(root.xz), 6).mul(tree.select(1, 0.5));
  const lean: N = swing.mul(reach).mul(uSway.y).mul(0.035);
  const free: N = uv().y.sub(select(spray, 0.08, 0));
  const flutter: N = sin(uSway.x.mul(3.7).add(part.z.mul(53))).mul(uSway.y).mul(0.025).mul(float(1).sub(part.x)).mul(step(0.3, reach)).mul(free);
  // The birch's outer boughs bow down. Hang each terminal spray from its
  // attachment, so the twigs stay joined to the wood in leaf and in winter.
  const droop: N = select(birch.and(tree), reach.mul(reach).mul(.23).add(select(spray, free.mul(.46), 0)), 0);
  return vec3(p.x.mul(wide).add(uSway.z.mul(lean)), y.add(flutter).sub(droop), p.z.mul(wide).add(uSway.w.mul(lean)));
};

const uSunDir: N = (() => {
  const u = uniform(SUN_DIR.value.clone()).setGroup(renderGroup);
  u.onRenderUpdate(() => { u.value.copy(SUN_DIR.value); return u.value; });
  return u;
})();
const uSunLight: N = followColor(SUN_LIGHT);
const uLeafLight: N = follow(LEAF_LIGHT), uLeafVary: N = follow(LEAF_VARY);

function material() {
  const m = new MeshLambertNodeMaterial({ side: THREE.DoubleSide }) as N;
  const proto = Object.getPrototypeOf(m);
  m.name = 'street-trees';
  m.setupPosition = function (builder: N) {
    shareInstances(builder);
    positionLocal.assign(shaped());
    return proto.setupPosition.call(this, builder);
  };
  m.castShadowPositionNode = instanceMatrix().mul(vec4(shaped(), 1)).xyz;

  // A card: leaves until the tree has shed this far, then twigs (the atlas's two halves).
  const card: N = uv();
  // (One read: which of the atlas's three pictures is chosen by the card, not all read and
  // mixed: leaves, bare twigs, or a conifer's bough.)
  const needles: N = step(part.y, BOUGH + 0.5);
  const column: N = mix(leafy().oneMinus(), 2, needles);
  // The atlas stems are at v=0, where each card joins the wood. TextureLoader
  // already flips the image on upload; another flip would attach the twig tips.
  const picture: N = Fn(() => sprays.sample(vec2(card.x.mul(0.96).add(0.02).add(column).div(3), card.y)));
  m.maskShadowNode = part.x.greaterThan(0.5).or((picture() as N).a.greaterThan(mix(0.35, 0.55, leafy().oneMinus())).and(leafy().greaterThan(0.5).or(fract(part.z.mul(7.13)).greaterThanEqual(0.5))));

  m.setupDiffuseColor = function (builder: N) {
    proto.setupDiffuseColor.call(this, builder);
    // Furrows rise up a trunk and follow the length of a sideways bough.
    // Young twigs have a smoother, warmer skin than the mature wood.
    const c: N = vec3(0).toVar();
    If(part.x.equal(FLORET), () => {
      c.assign(mix(vec3(.94, .88, .70), vec3(.91, .72, .78), own).mul(part.w));
    }).ElseIf(part.x.greaterThan(.5), () => {
      const barkUV: N = vec2(card.x, select(card.y.lessThan(0), positionWorld.y.mul(1.1), card.y));
      // Crosswise fissures in the birch's pale bark. Its fine twigs stay brown.
      const grain: N = bark.sample(select(birch, barkUV.yx.mul(vec2(1.6, .35)), barkUV)).rgb.mul(1.7);
      const wood: N = mix(vec3(.12, .092, .075), grain, smoothstep(.15, 1, part.w));
      c.assign(wood);
      If(birch, () => {
        const silver: N = mix(vec3(.12, .10, .085), vec3(.84, .82, .76), smoothstep(.04, .20, grain.r));
        c.assign(mix(wood, silver, smoothstep(.21, .85, part.w)));
      });
    }).Else(() => {
      const p: N = picture().toVar();
      // (A bare spray is thinner than the same card in leaf, and two cards in five show nothing:
      // with every card a full fan of twigs a winter crown was a dark thicket.)
      const thin: N = leafy().oneMinus();
      If(p.a.lessThan(mix(0.35, 0.55, thin)).or(thin.greaterThan(0.5).and(fract(part.z.mul(7.13)).lessThan(0.5).or(part.y.lessThan(CANOPY + 0.5)))), () => { Discard(); });
      // The leaves' colour through the year (yearColour in webgpu/trees.ts, by the card).
      const tree: N = diffuseColor.rgb;
      const pick: N = fract(own.mul(7.31).add(0.13));
      const shade: N = min(dot(tree, vec3(0.3, 0.59, 0.11)).div(0.15), 1.6);
      const fresh: N = tree.mul(mix(vec3(1), vec3(1.3, 1.25, 0.7), uSeason.z.mul(changes)));
      const autumn: N = mix(mix(vec3(0.58, 0.39, 0.03), vec3(0.32, 0.1, 0.02), smoothstep(0.25, 0.85, pick)), vec3(0.27, 0.03, 0.014), step(0.9, pick));
      const turned: N = clamp(uSeason.x.mul(1.7).sub(clamp(own.add(part.z.sub(0.5).mul(0.3)), 0, 1).mul(0.7)), 0, 1).mul(changes);
      // Darker inside the crown and on its underside, where the light has to come through leaves.
      const inside: N = mix(0.5, 1.12, smoothstep(0.35, 1, part.w));
      // Spray by spray the green varies: some darker and bluer, some lighter and yellower, as
      // leaves in the light and leaves turned from it, young and old, do on a real crown.
      const vary: N = fract(part.z.mul(13.7).add(own.mul(3.1)));
      const tone: N = mix(vec3(0.78, 0.84, 0.86), vec3(1.08, 1.06, 0.94), vary);
      const leaf: N = mix(fresh.mul(mix(vec3(1), tone, uLeafVary)), autumn.mul(shade).mul(0.7), turned).mul(p.rgb).mul(1.5).mul(inside);
      // Bare twigs are grey-brown, the buds' red only a tinge, and darker inside the crown.
      const twig: N = mix(p.rgb, vec3(dot(p.rgb, vec3(0.3, 0.59, 0.11))).mul(vec3(1.04, 0.98, 0.9)), 0.5).mul(mix(0.8, 1.3, smoothstep(0.35, 1, part.w)));
      c.assign(mix(twig, leaf, leafy()));
    });
    c.mulAssign(float(1).sub(uWet.mul(0.18)));
    If(uSnow.greaterThan(0.01), () => {
      const upward = dot(normalize(normalViewGeometry), cameraViewMatrix.mul(vec4(0, 1, 0, 0)).xyz);
      c.assign(mix(c, vec3(0.78, 0.8, 0.84), smoothstep(0.3, 0.8, upward).mul(smoothstep(0.2, 0.8, uSnow)).mul(mix(0.7, 0.35, part.x))));
    });
    diffuseColor.assign(vec4(c, 1));
  };
  // The cards' normals are the crown's (map/streetTree.ts), the same from both sides.
  m.setupNormal = () => normalize(normalViewGeometry);
  // Sunlight through the leaves: from below and behind a crown, looking towards the sun,
  // its outer leaves glow yellow-green with the light coming through them (more the more
  // nearly you look into the sun), and the side turned from the sun is never quite dull.
  // Not the wood, and less where the crown is thick. (No shadow test: a tree in a house's
  // shade glows a little too, at the crown's edge only.)
  const sunView: N = normalize(cameraViewMatrix.mul(vec4(uSunDir, 0)).xyz);
  const toward: N = max(dot(normalize(positionWorld.sub(cameraPosition)), uSunDir), 0);
  const away: N = max(dot(normalize(normalViewGeometry), sunView).negate(), 0);
  const outer: N = smoothstep(0.45, 1, part.w).mul(step(part.x, 0.5)).mul(leafy());
  const through: N = pow(toward, 6).mul(0.3).add(away.mul(0.08)).mul(outer).mul(float(1).sub(uWet.mul(0.5))).mul(uLeafLight);
  m.emissiveNode = diffuseColor.rgb.mul(vec3(1, 1.04, 0.82)).mul(uSunLight).mul(through);
  lampLit(m);
  return m as THREE.Material;
}

setStreetTreeMaterial(() => { loadStreetTrees(); return material(); }, STREET_TREES_READY);
