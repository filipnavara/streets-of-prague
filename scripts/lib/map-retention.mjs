// Pure retention rules, shared by the deployment helper and its offline tests.
export const mapName = /^(?:\d{4}-\d{2}-\d{2}(?:-[a-zA-Z0-9]+|[a-zA-Z])?|beta-[a-f0-9]{12})$/;
export function validateState(state) {
  if (state?.schema !== 1) throw new Error('Missing or unsupported R2 map retention state.');
  for (const channel of ['prod', 'beta']) {
    const s = state[channel];
    if (!s || !mapName.test(s.current) || !mapName.test(s.previous) || s.current === s.previous) {
      throw new Error(`Invalid current/previous maps for ${channel}.`);
    }
  }
  if (state.pending && !mapName.test(state.pending)) throw new Error('Invalid staged production map.');
  for (const [map, id] of Object.entries(state.jobs ?? {})) {
    if (!mapName.test(map) || !/^[a-zA-Z0-9][a-zA-Z0-9-]{0,127}$/.test(id)) throw new Error('Invalid saved deletion job.');
  }
  return state;
}
export function advance(state, channel, map) {
  validateState(state);
  if (!['prod', 'beta'].includes(channel) || !mapName.test(map)) throw new Error('Invalid deployment channel or map.');
  const next = structuredClone(state);
  if (next[channel].current !== map) next[channel] = { current: map, previous: next[channel].current };
  if (channel === 'prod' && next.pending === map) delete next.pending;
  return validateState(next);
}
export function retained(state) {
  validateState(state);
  return [...new Set([state.prod.current, state.prod.previous, state.beta.current, state.beta.previous, state.pending].filter(Boolean))].sort();
}
export function plan(state, folders) {
  const keep = retained(state);
  for (const folder of folders) {
    if (folder !== '_retention' && !mapName.test(folder)) throw new Error(`Unexpected R2 folder: ${folder}; refusing cleanup.`);
  }
  for (const map of keep) if (!folders.includes(map)) throw new Error(`Retained map is missing from R2: ${map}`);
  return { keep, remove: folders.filter((f) => f !== '_retention' && !keep.includes(f)).sort() };
}
export function lockRules(state) {
  return retained(state).map((map) => ({ id: `retain-${map}`, enabled: true, prefix: `${map}/`, condition: { type: 'Indefinite' } }));
}
export function obsoletePrefix(map, keep) {
  if (!mapName.test(map) || keep.includes(map)) throw new Error('Invalid obsolete map folder.');
  return `${map}/`;
}
export function validateJob(job, prefix) {
  if (!job?.id || job.jobType !== 'prefixDelete' || job.prefixDelete?.prefix !== prefix || job.prefixDelete.isBucketClear || !['ENQUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'].includes(job.status)) {
    throw new Error('Deletion job does not match the exact obsolete map folder.');
  }
  return job;
}
