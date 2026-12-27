/** How the PMS dashboards colour a score: one colour per band, from the dashboards' palette.
 * The colours are CSS variables of style.css, so they turn over with the dark theme. */

export interface Band {
	label: string
	/** Bars and the score text. */
	color: string
	/** Pills: background and text. */
	pill: { background: string; color: string; boxShadow?: string }
}

const BANDS = {
	poor: { color: "var(--band-poor)", pill: { background: "var(--band-poor-tint)", color: "var(--band-poor-ink)" } },
	average: { color: "var(--band-average)", pill: { background: "var(--band-average-tint)", color: "var(--band-average-ink)" } },
	good: { color: "var(--band-good)", pill: { background: "var(--band-good-tint)", color: "var(--band-good-ink)" } },
	excellent: { color: "var(--band-excellent)", pill: { background: "var(--band-excellent-tint)", color: "var(--band-excellent-ink)" } },
	none: { color: "var(--ch-line)", pill: { background: "transparent", color: "var(--ch-ink-3)" } },
}
type BandKey = keyof typeof BANDS

const band = (key: BandKey, label: string): Band => ({ label, ...BANDS[key] })
const missing = (score: number | null | undefined): score is null | undefined => score === null || score === undefined

/** A month's KPI score: Excellent from 90, Good from 75, Average from 60. */
export function kpiBand(score: number | null | undefined): Band {
	if (missing(score)) return band("none", "—")
	if (score >= 90) return band("excellent", "Excellent")
	if (score >= 75) return band("good", "Good")
	if (score >= 60) return band("average", "Average")
	return band("poor", "Needs Improvement")
}

/** The donut of the KPI Dashboard, in the order it lists them.  */
export const KPI_DISTRIBUTION = [
	{ key: "excellent", label: "Excellent (90-100)", color: "var(--band-excellent)" },
	{ key: "good", label: "Good (75-89)", color: "var(--band-good)" },
	{ key: "average", label: "Average (60-74)", color: "var(--band-average)" },
	{ key: "needs_improvement", label: "Needs Improvement (<60)", color: "var(--band-poor)" },
] as const

/** An overall score: Excellent from 90, Good from 70, Average from 40. */
export function overallBand(score: number | null | undefined): Band {
	if (missing(score)) return band("none", "—")
	if (score >= 90) return band("excellent", "Excellent")
	if (score >= 70) return band("good", "Good")
	if (score >= 40) return band("average", "Average")
	return band("poor", "Poor")
}

/** The donut of the Overall Score Dashboard: the bands of `overallBand`. */
export const OVERALL_DISTRIBUTION = [
	{ key: "Excellent", label: "Excellent (90-100)", color: "var(--band-excellent)" },
	{ key: "Good", label: "Good (70-89)", color: "var(--band-good)" },
	{ key: "Average", label: "Average (40-69)", color: "var(--band-average)" },
	{ key: "Poor", label: "Poor (<40)", color: "var(--band-poor)" },
] as const

/** The pill of an overall remark: by a word of the remark itself, else by the score's band. */
export function remarkPill(remark: string | null | undefined, score: number | null | undefined): Band["pill"] {
	const text = (remark || "").toLowerCase()
	if (text.includes("excellent")) return BANDS.excellent.pill
	if (text.includes("good")) return BANDS.good.pill
	if (text.includes("average")) return BANDS.average.pill
	if (text.includes("poor")) return BANDS.poor.pill
	if (!text || text.includes("not captured") || text.includes("no remark")) return BANDS.none.pill
	return overallBand(score).pill
}

export const percent = (score: number | null | undefined) => (missing(score) ? "—" : `${score.toFixed(2)}%`)

/** The colour of a band's score ring, by the band's label: the colours of the distribution. */
export function ringColors(label: string): string[] {
	if (label === "Excellent") return [BANDS.excellent.color]
	if (label === "Good") return [BANDS.good.color]
	if (label === "Average") return [BANDS.average.color]
	return [BANDS.poor.color]
}
