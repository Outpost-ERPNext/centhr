/** How the PMS dashboards colour a score. The colours follow the dashboards of the company sites. */

export interface Band {
	label: string
	/** Bars and the score text. */
	color: string
	/** Pills: background and text. */
	pill: { background: string; color: string }
}

const GREEN_PILL = { background: "#e8f9ee", color: "#15803d" }
const BANDS = {
	poor: { color: "#ef4444", pill: { background: "#fdecec", color: "#dc2626" } },
	average: { color: "#f59e0b", pill: { background: "#fef3e0", color: "#b45309" } },
	good: { color: "#22c55e", pill: GREEN_PILL },
	excellent: { color: "#16a34a", pill: GREEN_PILL },
	none: { color: "#d1d5db", pill: { background: "#f1f2f4", color: "#6b7280" } },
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

/** The donut of the KPI Dashboard, in the order it lists them. Good is blue here and green in the table. */
export const KPI_DISTRIBUTION = [
	{ key: "excellent", label: "Excellent (90-100)", color: "#16a34a" },
	{ key: "good", label: "Good (75-89)", color: "#2563eb" },
	{ key: "average", label: "Average (60-74)", color: "#f59e0b" },
	{ key: "needs_improvement", label: "Needs Improvement (<60)", color: "#ef4444" },
] as const

/** An overall score: Excellent from 90, Good from 70, Average from 40. */
export function overallBand(score: number | null | undefined): Band {
	if (missing(score)) return band("none", "—")
	if (score >= 90) return band("excellent", "Excellent")
	if (score >= 70) return band("good", "Good")
	if (score >= 40) return band("average", "Average")
	return band("poor", "Poor")
}

/** The donut of the Overall Score Dashboard: the bands of `overallBand`, blue for Good as on the KPI Dashboard. */
export const OVERALL_DISTRIBUTION = [
	{ key: "Excellent", label: "Excellent (90-100)", color: "#16a34a" },
	{ key: "Good", label: "Good (70-89)", color: "#2563eb" },
	{ key: "Average", label: "Average (40-69)", color: "#f59e0b" },
	{ key: "Poor", label: "Poor (<40)", color: "#ef4444" },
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
	if (label === "Excellent") return ["#16a34a"]
	if (label === "Good") return ["#2563eb"]
	if (label === "Average") return ["#f59e0b"]
	return ["#ef4444"]
}
