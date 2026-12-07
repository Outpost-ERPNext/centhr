<template>
	<PageHeader :crumbs="crumbs" />

	<div class="flex-1 overflow-y-auto bg-[#e8f1fa] dark:bg-ch-sb">
		<div v-if="loading" class="flex justify-center py-20"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>

		<div v-else-if="!form" class="mx-auto flex max-w-md flex-col items-center gap-3 px-5 py-20 text-center">
			<span class="lucide-file-x size-6 text-ch-ink-4" />
			<p class="text-sm text-ch-ink-2">{{ error || "This review is not asked of you." }}</p>
			<Button route="/pms/feedback" label="Back to 360 Feedback" />
		</div>

		<!-- Shown once the reviewer has submitted -->
		<div v-else-if="finished" class="flex justify-center px-4 py-10 sm:py-16">
			<section class="flex w-full max-w-[580px] flex-col items-center rounded-[32px] bg-ch-surface px-6 py-14 text-center sm:px-12">
				<span class="mb-9 flex size-[100px] items-center justify-center rounded-full border-[9px] border-[#bfebc5]">
					<span class="lucide-check size-11 text-[#28a745]" />
				</span>
				<p class="text-[19px] text-ch-ink-2">Review Complete for</p>
				<p class="mb-9 mt-1 text-[24px] font-semibold text-ch-ink">{{ form.reviewee_name }}</p>
				<button type="button" class="h-11 w-60 rounded-4 bg-[#173e87] text-[15px] font-medium text-white hover:bg-[#1a4fa0]" @click="router.push('/pms/feedback')">
					Okay
				</button>
			</section>
		</div>

		<div v-else class="mx-auto flex max-w-[686px] flex-col gap-3 px-3 py-4 sm:px-6">
			<img v-if="form.company_logo" :src="form.company_logo" alt="" class="h-9 max-w-[180px] self-start object-contain" />

			<!-- Who the review is about -->
			<section class="flex items-center gap-4 rounded-[20px] bg-ch-surface px-4 py-3 sm:px-6">
				<span class="flex size-12 shrink-0 items-center justify-center rounded-full text-[15px] font-semibold text-[#1a1a1a] sm:size-14" :style="{ background: avatarColour(form.reviewee_name) }">
					{{ initials(form.reviewee_name) }}
				</span>
				<div class="flex min-w-0 flex-1 flex-col gap-0.5">
					<span class="text-[13px] text-ch-ink-3">{{ form.is_reviewer ? "You are reviewing" : `${form.reviewer_name} reviews, as ${asWho}` }}</span>
					<span class="truncate text-[18px] font-semibold text-[#173e87] dark:text-ch-ink">{{ form.reviewee_name }}</span>
					<span class="truncate text-[13px] text-ch-ink-3">{{ [form.reviewee_designation, form.department].filter(Boolean).join(" • ") }}</span>
				</div>
				<div class="hidden shrink-0 text-right text-[12.5px] text-ch-ink-3 sm:block">
					<div>{{ form.quarter }} {{ form.fiscal_year }}</div>
					<div v-if="form.is_reviewer">As {{ asWho }}</div>
				</div>
			</section>

			<p v-if="note" class="rounded-4 bg-ch-surface/70 px-4 py-2 text-[13px] text-ch-ink-2">{{ note }}</p>

			<!-- One question at a time -->
			<section class="flex min-h-[420px] flex-col rounded-[28px] border border-black/5 bg-ch-surface px-5 pb-4 pt-5 shadow-[0_8px_40px_rgba(23,62,135,0.10)] sm:px-9">
				<p class="mb-3 text-right text-[13px] font-semibold tracking-[0.04em] text-[#173e87] dark:text-ch-ink-2">QUESTION {{ current + 1 }} OF {{ total }}</p>
				<div class="mb-2 flex flex-col gap-1.5">
					<h2 class="text-[20px] font-semibold text-ch-ink">{{ category.name }}</h2>
					<div class="flex gap-[7px]" aria-hidden="true">
						<span v-for="dot in category.count" :key="dot" class="h-[7px] w-11 rounded-full" :class="dot <= category.position ? 'bg-[#28a745]' : 'bg-[#dff2e3] dark:bg-ch-subtle-2'" />
					</div>
				</div>
				<p class="mt-1 text-[16px] font-semibold leading-snug text-ch-ink">{{ question.question }}</p>
				<RatingStars v-model="ratings[current]" class="my-3" :readonly="!canSubmit" :label="`Rating for question ${current + 1}`" />
				<label class="flex flex-1 gap-2 rounded-4 bg-ch-subtle px-3.5 py-2.5">
					<span class="lucide-message-square mt-0.5 size-[18px] shrink-0 text-ch-ink-4" aria-hidden="true" />
					<span class="sr-only">Remark for question {{ current + 1 }}</span>
					<textarea
						v-model="remarks[current]"
						:readonly="!canSubmit"
						:placeholder="canSubmit ? 'Share specific examples or additional feedback' : 'No remark'"
						class="min-h-[110px] flex-1 resize-none border-0 bg-transparent p-0 text-[14px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-0"
					/>
				</label>
				<div class="flex justify-end gap-4 pt-3">
					<button type="button" class="h-9 w-[120px] rounded-4 border-[1.5px] border-[#173e87] text-[13px] font-medium text-[#173e87] hover:bg-[#173e87]/5 dark:border-ch-line dark:text-ch-ink" :class="{ invisible: current === 0 }" @click="go(current - 1)">
						Back
					</button>
					<button v-if="!last" type="button" class="h-9 w-[136px] rounded-4 bg-[#173e87] text-[13px] font-medium text-white hover:bg-[#1a4fa0]" @click="go(current + 1)">Next</button>
					<button
						v-else-if="canSubmit"
						type="button"
						class="h-9 w-[180px] rounded-4 bg-[#28a745] text-[13px] font-medium text-white hover:bg-[#1e9437] disabled:cursor-not-allowed disabled:bg-[#a0aec0]"
						:disabled="rated < total || submitting"
						:title="rated < total ? `Rate every question first: ${rated} of ${total} rated` : undefined"
						@click="confirmSubmit"
					>
						{{ submitting ? "Submitting…" : "Submit Feedback" }}
					</button>
				</div>
			</section>

			<nav class="flex flex-wrap justify-center gap-1" aria-label="Questions">
				<button
					v-for="(_, index) in form.questions"
					:key="index"
					type="button"
					class="flex size-[42px] items-center justify-center rounded-[9px] text-[14px] font-medium"
					:class="navClass(index)"
					:aria-current="index === current ? 'step' : undefined"
					:aria-label="`Question ${index + 1}${ratings[index] ? ', rated' : ''}`"
					@click="go(index)"
				>
					{{ index + 1 }}
				</button>
			</nav>

			<section v-if="!canSubmit && form.remarks" class="rounded-5 bg-ch-surface px-4 py-3 text-[13px]">
				<p class="text-ch-ink-3">Overall remarks</p>
				<p class="whitespace-pre-line text-ch-ink">{{ form.remarks }}</p>
			</section>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import { useRouter } from "vue-router"
import { Button, LoadingIndicator, dialog } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import RatingStars from "@/components/RatingStars.vue"
import { getReviewForm, submitReview, type ReviewForm } from "@/data/pmsReview"
import { formatDate, initials } from "@/utils/format"

/** A 360 review, one question at a time. The reviewer rates and submits it; HR reads it. */
const props = defineProps<{ allocation: string }>()
const router = useRouter()

const AVATAR_COLOURS = ["#c3e1ff", "#fff3c3", "#dbc3ff", "#c3ffd1", "#ffd1c3", "#ffc3e8"]
const DEFAULT_CATEGORY = "Performance Evaluation"

const form = ref<ReviewForm | null>(null)
const loading = ref(true)
const error = ref("")
const ratings = ref<(number | null)[]>([])
const remarks = ref<string[]>([])
const current = ref(0)
const submitting = ref(false)
const finished = ref(false)

async function load() {
	try {
		const data = await getReviewForm(props.allocation)
		form.value = data
		ratings.value = data.questions.map((_, index) => data.ratings[index] ?? null)
		remarks.value = data.questions.map((_, index) => data.question_remarks[index] || "")
	} catch (e: any) {
		error.value = e?.messages?.[0] || ""
	} finally {
		loading.value = false
	}
}
load()

const canSubmit = computed(() => !!form.value?.is_reviewer && form.value.status !== "Completed")
const total = computed(() => form.value?.questions.length || 0)
const question = computed(() => form.value!.questions[current.value])
const last = computed(() => current.value === total.value - 1)
const rated = computed(() => ratings.value.filter(Boolean).length)
const asWho = computed(() => (form.value?.relationship_type === "Peers" ? "a peer" : "line manager"))

const crumbs = computed(() => {
	if (!form.value) return [{ label: "Review" }]
	const back = form.value.is_reviewer ? { label: "360 Feedback", route: "/pms/feedback" } : { label: "Form Submission Status", route: "/pms/review-status" }
	return [back, { label: form.value.reviewee_name }]
})

/** Why the form cannot be filled in, when it cannot. */
const note = computed(() => {
	const f = form.value!
	if (f.status === "Completed") {
		const on = f.review_date ? ` on ${formatDate(f.review_date)}` : ""
		return f.is_reviewer ? `You submitted this review${on}. It can no longer be changed.` : `Submitted${on}.`
	}
	return f.is_reviewer ? "" : `${f.reviewer_name} has not given this review yet.`
})

// The questions of one trait form a category; the dots show how far into it the reviewer is
const category = computed(() => {
	const name = (index: number) => form.value!.questions[index].question_trait || DEFAULT_CATEGORY
	const own = name(current.value)
	const members = form.value!.questions.map((_, index) => index).filter((index) => name(index) === own)
	return { name: own, count: members.length, position: members.indexOf(current.value) + 1 }
})

function go(index: number) {
	if (index >= 0 && index < total.value) current.value = index
}

function navClass(index: number) {
	if (index === current.value) return "border-2 border-[#28a745] bg-ch-surface text-ch-ink"
	if (ratings.value[index]) return "border-2 border-[#28a745] bg-[#28a745] text-white"
	return "border border-ch-line bg-ch-surface text-ch-ink"
}

function avatarColour(name: string) {
	let hash = 0
	for (const char of name || "") hash = (hash * 31 + char.charCodeAt(0)) & 0xffff
	return AVATAR_COLOURS[hash % AVATAR_COLOURS.length]
}

function confirmSubmit() {
	dialog.confirm({
		title: "Submit review",
		message: `Submit your review of ${form.value!.reviewee_name}? It cannot be changed afterwards.`,
		confirmLabel: "Submit",
		onConfirm: submit,
	})
}

async function submit() {
	submitting.value = true
	try {
		const answers = ratings.value.map((rating, index) => ({ rating: rating!, remarks: remarks.value[index] || undefined }))
		await submitReview(props.allocation, answers, "")
		finished.value = true
	} finally {
		submitting.value = false
	}
}
</script>
