import { api } from "@/data/api"
import { MONTHS } from "@/data/pms"

const METHOD = "centhr.pms.api"

export const QUARTERS: Record<string, string[]> = {
	Q1: ["Jan", "Feb", "Mar"],
	Q2: ["Apr", "May", "Jun"],
	Q3: ["Jul", "Aug", "Sep"],
	Q4: ["Oct", "Nov", "Dec"],
}

export function currentQuarter(): string {
	const month = MONTHS[new Date().getMonth()]
	return Object.keys(QUARTERS).find((quarter) => QUARTERS[quarter].includes(month))!
}

/** The quarter every 360 review page works on; company and department narrow it. */
export interface QuarterScope {
	fiscalYear: string
	quarter: string
	company: string
	department: string
}

function scopeArgs(scope: QuarterScope) {
	return {
		fiscal_year: scope.fiscalYear,
		quarter: scope.quarter,
		company: scope.company || undefined,
		department: scope.department || undefined,
	}
}

// Weight & 360 Assignment

/** Makes the weights of these departments final, or of every department of the setup. */
export function submit360Departments(name: string, departments?: string[]) {
	return api<number>(`${METHOD}.submit_360_departments`, { name, departments })
}

export function reopen360Department(name: string, department: string) {
	return api<void>(`${METHOD}.reopen_360_department`, { name, department })
}

// Create PMS Form

export interface FormQuestion {
	question: string
	question_trait?: string | null
}
export interface BuildOutcome {
	created: string[]
	updated: string[]
	skipped: { employee: string; employee_name: string; reason: string }[]
}

/** Who gets the questions within the scope: one designation, or one employee. */
export interface QuestionnaireTarget {
	designation?: string
	employee?: string
}

export function createQuestionnaires(scope: QuarterScope, questions: FormQuestion[], target: QuestionnaireTarget, preview: boolean) {
	return api<BuildOutcome>(`${METHOD}.create_questionnaires`, {
		company: scope.company,
		fiscal_year: scope.fiscalYear,
		quarter: scope.quarter,
		questions,
		departments: scope.department ? [scope.department] : undefined,
		designation: target.designation || undefined,
		employee: target.employee || undefined,
		preview: preview ? 1 : 0,
	})
}

export function sendMeSkippedEmployees(scope: QuarterScope, skipped: BuildOutcome["skipped"]) {
	return api<number>(`${METHOD}.send_me_skipped_employees`, {
		company: scope.company,
		fiscal_year: scope.fiscalYear,
		quarter: scope.quarter,
		skipped,
	})
}

// Form Dashboard

export interface QuestionnaireRow {
	name: string
	employee: string
	employee_name: string
	company: string
	department: string | null
	status: "Open" | "Completed"
	questions: number
	reviews_total: number
	reviews_done: number
}

export function getQuestionnaires(scope: QuarterScope) {
	return api<QuestionnaireRow[]>(`${METHOD}.get_questionnaires`, scopeArgs(scope))
}

export function closeQuestionnaires(names: string[]) {
	return api<{ closed: string[]; failed: { questionnaire: string; error: string }[] }>(`${METHOD}.close_questionnaires`, { names })
}

export function reopenQuestionnaire(name: string) {
	return api<void>(`${METHOD}.reopen_questionnaire`, { name })
}

// Reviews

export interface ReviewRow {
	name: string
	reviewee: string
	reviewee_name: string
	reviewer?: string
	reviewer_name?: string
	company?: string
	department: string | null
	relationship_type: string
	fiscal_year?: string
	quarter?: string
	status: "Pending" | "Completed"
	review_date: string | null
	/** Of a submitted review, on Form Submission Status. */
	average_rating?: number | null
	rating_score?: number | null
	designation?: string | null
	/** The reviewee's 360 score so far, from all their reviews that are in. */
	reviewee_score?: number | null
}

export function getReviewStatus(scope: QuarterScope) {
	return api<ReviewRow[]>(`${METHOD}.get_review_status`, scopeArgs(scope))
}

export function getMyReviews() {
	return api<ReviewRow[]>(`${METHOD}.get_my_reviews`)
}

export interface FeedbackHome {
	/** None when the login is not linked to an employee. */
	employee: string | null
	employee_name: string | null
	company_logo: string | null
	reviews: ReviewRow[]
}

export function getFeedbackHome() {
	return api<FeedbackHome>(`${METHOD}.get_feedback_home`)
}

export interface ReviewForm {
	allocation: string
	reviewee: string
	reviewee_name: string
	reviewee_designation: string | null
	department: string | null
	reviewer_name: string
	/** False when HR reads a review someone else gives. */
	is_reviewer: boolean
	relationship_type: string
	fiscal_year: string
	quarter: string
	status: "Pending" | "Completed"
	review_date: string | null
	company_logo: string | null
	questions: { question: string; question_trait: string | null }[]
	ratings: number[]
	question_remarks: (string | null)[]
	remarks: string | null
}

export function getReviewForm(allocation: string) {
	return api<ReviewForm>(`${METHOD}.get_review_form`, { allocation })
}

export function submitReview(allocation: string, answers: { rating: number; remarks?: string }[], remarks: string) {
	return api<string>(`${METHOD}.submit_review`, { allocation, answers, remarks: remarks || undefined })
}

// Results

export function generateScoreSheets(scope: QuarterScope) {
	return api<{ created: string[]; existing: number; not_ready: number }>(`${METHOD}.generate_score_sheets`, {
		company: scope.company,
		fiscal_year: scope.fiscalYear,
		quarter: scope.quarter,
	})
}

/** HR's own increment for one employee; null goes back to the increment bands. */
export function setScoreSheetIncrement(name: string, percent: number | null) {
	return api<void>(`${METHOD}.set_score_sheet_increment`, { name, percent: percent ?? undefined })
}

export function decideScoreSheets(names: string[], decision: "approve" | "reject") {
	return api<number>(`${METHOD}.decide_score_sheets`, { names, decision })
}
