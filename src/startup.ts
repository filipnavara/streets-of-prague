// Startup coordination is independent of the scene, so ordering and failure paths can
// be checked without a GPU. Coordinates stay local and never enter telemetry.
export type StartPoint = readonly [number, number];
const same = (a: StartPoint, b: StartPoint) => a[0] === b[0] && a[1] === b[1];

export class StartPreparation {
  private wanted: StartPoint;
  private prepared: StartPoint;
  private running: Promise<void> | null = null;
  constructor(initial: StartPoint, private load: (point: StartPoint) => Promise<void>) {
    this.wanted = this.prepared = initial;
  }
  get busy() { return this.running !== null; }
  select(point: StartPoint): Promise<void> {
    this.wanted = point;
    if (!this.running && !same(this.prepared, point)) {
      this.running = this.drain().finally(() => { this.running = null; });
    }
    return this.running ?? Promise.resolve();
  }
  private async drain() {
    while (!same(this.prepared, this.wanted)) {
      const point = this.wanted;
      try { await this.load(point); }
      catch (error) {
        // An obsolete failure must not discard the newer choice waiting behind it.
        if (same(point, this.wanted)) throw error;
        continue;
      }
      this.prepared = point;
    }
  }
}

export type StartupFields = Record<string, string | number>;
export class StartupTiming {
  stage = 'boot';
  private menuAt = 0;
  private clickAt = 0;
  private ended = false;
  readonly log: StartupFields[] = [];
  constructor(private report: (fields: StartupFields) => void,
    private now = () => performance.now()) {
    this.emit('begun');
  }
  private emit(milestone: string) {
    const fields = { milestone, stage: this.stage, elapsedMs: Math.round(this.now()),
      menuReadyMs: Math.round(this.menuAt), startClickMs: Math.round(this.clickAt),
      afterClickMs: this.clickAt ? Math.round(this.now() - this.clickAt) : 0 };
    this.log.push(fields);
    this.report(fields);
  }
  checkpoint(milestone: string) { this.emit(milestone); }
  menuReady() { this.menuAt = this.now(); this.stage = 'menu'; this.emit('menu-ready'); }
  clicked() { if (!this.clickAt) { this.clickAt = this.now(); this.emit('start-clicked'); } }
  playable() { if (!this.ended) { this.stage = 'play'; this.emit('playable'); this.ended = true; } }
  failed() { if (!this.ended) { this.emit('failed'); this.ended = true; } }
  left() { if (!this.ended) this.emit('left-before-play'); }
}
