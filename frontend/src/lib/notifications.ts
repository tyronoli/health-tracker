export type Option = { value: number; label: string }

export const LEAD_OPTIONS: Option[] = [
    { value: 60, label: '1 hour before' },
    { value: 180, label: '3 hours before' },
    { value: 1440, label: '1 day before' },
    { value: 2880, label: '2 days before' },
    { value: 10080, label: '1 week before' },
]

export const GRACE_OPTIONS: Option[] = [
    { value: 15, label: '15 minutes' },
    { value: 30, label: '30 minutes' },
    { value: 60, label: '1 hour' },
    { value: 120, label: '2 hours' },
    { value: 240, label: '4 hours' },
    { value: 480, label: '8 hours' },
]

/** The API accepts any value in a range. If the saved one is not a preset, show it as well. */
export function withCurrent(options: Option[], current: number, describe: (minutes: number) => string): Option[] {
    if (options.some((option) => option.value === current)) return options
    return [...options, { value: current, label: describe(current) }].sort((a, b) => a.value - b.value)
}