import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { validateSlicePhaseTransport } from '../ui-app/lib/tesser3takt-slice-phase.ts';

// Internal bridge. The Python entry point regenerates the reference from the pinned producer.
const { candidate, reference } = JSON.parse(readFileSync(0, 'utf8'));
const errors = [];
if (!candidate || !isDeepStrictEqual(Object.keys(candidate).sort(), Object.keys(reference).sort())) {
  errors.push('Expected the complete toy-phase-replay/v1 export');
} else {
  for (const key of ['scope', 'winding', 'run', 'source', 'target', 'transform']) {
    if (!isDeepStrictEqual(candidate[key], reference[key])) {
      errors.push(`Replayed ${key} differs from the declared model or producer observation`);
    }
  }
  const receipt = candidate.receipt;
  if (!receipt || !isDeepStrictEqual(Object.keys(receipt).sort(), Object.keys(reference.receipt).sort())
      || !isDeepStrictEqual(receipt.provenance, reference.receipt.provenance)) {
    errors.push('Unexpected receipt shape or provenance');
  }
  const result = validateSlicePhaseTransport(receipt, reference.source, reference.target, reference.transform);
  errors.push(...result.errors);
}
if (errors.length) {
  console.error(errors.join('\n'));
  process.exitCode = 1;
}
