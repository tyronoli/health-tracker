/** The timezone of this browser, and every timezone the browser knows, for pickers. */
export const browserZone = Intl.DateTimeFormat().resolvedOptions().timeZone
export const zones = Array.from(new Set([browserZone, 'UTC', ...Intl.supportedValuesOf('timeZone')])).sort()