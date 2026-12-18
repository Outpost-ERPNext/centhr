/** How the PMS dashboards colour a score: a ramp of the dashboards' palette, darkest for the best band.
 * The colours are CSS variables of style.css, so they turn over with the dark theme. */

export interface Band {
	label: string
	/** Bars and the score text. */
	color: string
	/** Pills: background and text. */
	pill: { background: string; color: string; boxShadow?: string }
}

const BANDS = {
	poor: { color: "var(--pms-mist)", pill: { background: "var(--pms-wash)", color: "var(--pms-slate)", boxShadow: "inset 0 0 0 1px var(--pms-mist)" } },
	average: { color: "var(--pms-steel)", pill: { background: "var(--pms-mist)", color: "var(--pms-ink)" } },
	good: { color: "var(--pms-slate)", pill: { background: "var(--pms-slate)", color: "var(--pms-paper)" } },
	excellent: { color: "var(--pms-ink)", pill: { background: "var(--pms-ink)", color: "var(--pms-paper)" } },
	none: { color: "var(--pms-mist)", pill: { background: "transparent", color: "var(--pms-steel)" } },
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

/** The donut of the KPI Dashboard, in the order it lists them. In the ramp of the palette. */
export const KPI_DISTRIBUTION = [
	{ key: "excellent", label: "Excellent (90-100)", color: "var(--pms-ink)" },
	{ key: "good", label: "Good (75-89)", color: "var(--pms-slate)" },
	{ key: "average", label: "Average (60-74)", color: "var(--pms-steel)" },
	{ key: "needs_improvement", label: "Needs Improvement (<60)", color: "var(--pms-mist)" },
] as const

/** An overall score: Excellent from 90, Good from 70, Average from 40. */
export function overallBand(score: number | null | undefined): Band {
	if (missing(score)) return band("none", "—")
	if (score >= 90) return band("excellent", "Excellent")
	if (score >= 70) return band("good", "Good")
	if (score >= 40) return band("average", "Average")
	return band("poor", "Poor")
}

/** The donut of the Overall Score Dashboard: the bands of `overallBand`, in the ramp of the palette. */
export const OVERALL_DISTRIBUTION = [
	{ key: "Excellent", label: "Excellent (90-100)", color: "var(--pms-ink)" },
	{ key: "Good", label: "Good (70-89)", color: "var(--pms-slate)" },
	{ key: "Average", label: "Average (40-69)", color: "var(--pms-steel)" },
	{ key: "Poor", label: "Poor (<40)", color: "var(--pms-mist)" },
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
