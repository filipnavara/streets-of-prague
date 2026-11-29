import * as THREE from 'three';

export type CompileCollection = (compile: () => Promise<unknown>) => Promise<unknown>;
export type ModelCompiler = (model: THREE.Object3D, collect?: CompileCollection) => Promise<unknown>;

// Keep asynchronous builds from clearing three.js's shared preparation state
// underneath one another. Temporary scene changes belong inside a queued job.
export class CompileQueue {
  private tail: Promise<unknown> = Promise.resolve();
  run<T>(work: () => Promise<T>) {
    const result = this.tail.then(work);
    this.tail = result.catch(() => {});
    return result;
  }
}

// Keep representative meshes alive so their shared geometry, shader builders and
// pipelines can serve the visible models. Only the helper objects are owned here;
// their geometry and materials are borrowed from the visible models.
export class ModelWarmup {
  private model: THREE.Group | null = null;
  private pending: Promise<void> | null = null;
  private ready = '';
  private epoch = 0;
  private retryAt = 0;
  private disposed = false;
  private invalidate = () => { this.epoch++; this.ready = ''; };

  constructor(private make: () => Promise<THREE.Group>, private materials: THREE.Material[]) {
    for (const material of materials) material.addEventListener('dispose', this.invalidate);
  }

  ensure(key: string, compile?: ModelCompiler) {
    if (!compile) return true;
    if (this.disposed) return false;
    const version = `${this.epoch}/${key}`;
    if (this.ready === version) return true;
    if (!this.pending && performance.now() >= this.retryAt) {
      this.pending = (async () => {
        this.model ??= await this.make();
        if (this.disposed) return;
        await compile(this.model);
        if (!this.disposed && version === `${this.epoch}/${key}`) this.ready = version;
      })().catch(() => {
        // Keep the existing exterior if a model or pipeline could not be prepared.
        this.retryAt = performance.now() + 5000;
      }).finally(() => {
        this.pending = null;
        if (this.disposed) this.release();
      });
    }
    return false;
  }

  private release() {
    this.model?.traverse(object => object.dispose());
    this.model = null;
  }

  dispose() {
    if (this.disposed) return;
    this.disposed = true;
    for (const material of this.materials) material.removeEventListener('dispose', this.invalidate);
    // compileAsync may still be using the objects. Retire them after it settles.
    if (!this.pending) this.release();
  }
}
