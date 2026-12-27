await t.go([50.0838,14.4349]);
const d=window.__drive,w=d.world;
return {loaded:[...w.loaded.entries()].map(([k,t])=>[k,!!t.solved,t.solved?.rects,t.base,t.ms]), idx:w.index.solved, me:[d.walker.x,d.walker.y]};
