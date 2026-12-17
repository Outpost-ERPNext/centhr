type Row = Record<string, any>

// The weights a KPI can have go up in steps of 5, see KPI Template Item
const STEP = 5
const FULL = 100

const weightOf = (row: Row) => Number(row.weight) || 0
export const totalWeight = (rows: Row[] | null | undefined) => (rows || []).reduce((sum, row) => sum + weightOf(row), 0)

/**
 * The rows after an edit, with their weights brought back to 100 where that is clear: a new row gets
 * what is left, and a changed weight is made up by the rows below it, or by the other row of two.
 * 70 in the first row gives the second one 30. Rows above the changed one stay as HR set them.
 */
export function balanceWeights(rows: Row[], before: Row[]): Row[] {
	const left = FULL - totalWeight(rows)
	if (!left) return rows
	if (rows.length === before.length + 1) {
		const added = rows[rows.length - 1]
		return !weightOf(added) && left > 0 ? [...rows.slice(0, -1), { ...added, weight: String(left) }] : rows
	}
	const changed = rows.length === before.length ? rows.flatMap((row, index) => (weightOf(row) !== weightOf(before[index]) ? [index] : [])) : []
	if (changed.length !== 1 || !weightOf(rows[changed[0]])) return rows

	const index = changed[0]
	const others = index < rows.length - 1 ? rows.slice(index + 1) : rows.length === 2 ? [rows[0]] : []
	const shares = share(left + totalWeight(others), others.length)
	if (!shares) return rows
	return rows.map((row) => (others.includes(row) ? { ...row, weight: String(shares[others.indexOf(row)]) } : row))
}

/** `total` over `count` rows in steps of 5, the first rows taking what does not divide. Null when a row would get nothing. */
function share(total: number, count: number): number[] | null {
	const steps = total / STEP
	if (!count || steps < count) return null
	return Array.from({ length: count }, (_, index) => (Math.floor(steps / count) + (index < steps % count ? 1 : 0)) * STEP)
}
