<template>
	<Dialog :open="!!review" :title="`Form Response — ${review?.name || ''}`" size="4xl" @update:open="(value) => !value && emit('close')">
		<div v-if="form" class="flex flex-col gap-3 text-[13px]">
			<dl class="grid grid-cols-1 gap-x-6 gap-y-1.5 sm:grid-cols-2">
				<div v-for="fact in facts" :key="fact.label" class="flex items-center gap-2">
					<dt class="w-24 shrink-0 text-ch-ink-3">{{ fact.label }}</dt>
					<dd class="min-w-0 truncate text-ch-ink">
						<RatingStars v-if="fact.stars" readonly :model-value="fact.stars" :size="15" />
						<span :class="{ 'font-medium': fact.id }">{{ fact.value }}</span>
						<span v-if="fact.id" class="text-ch-ink-3"> ({{ fact.id }})</span>
					</dd>
				</div>
			</dl>
			<div class="max-h-[50vh] overflow-auto rounded-4 border border-ch-line">
				<table class="w-full text-left">
					<thead class="sticky top-0 bg-ch-subtle text-ch-ink-2">
						<tr>
							<th class="w-10 px-3 py-1.5 font-medium">#</th>
							<th class="px-2 py-1.5 font-medium">Question</th>
							<th class="w-[140px] px-2 py-1.5 font-medium">Rating</th>
							<th class="w-[32%] px-2 py-1.5 font-medium">Comments</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="(question, index) in form.questions" :key="index" class="border-t border-ch-line align-top">
							<td class="px-3 py-1.5 tabular-nums text-ch-ink-3">{{ index + 1 }}</td>
							<td class="px-2 py-1.5 text-ch-ink">{{ question.question }}</td>
							<td class="whitespace-nowrap px-2 py-1.5">
								<template v-if="given"><RatingStars readonly :model-value="form.ratings[index] || 0" :size="15" /> <span class="text-ch-ink-3">({{ form.ratings[index] || 0 }})</span></template>
								<span v-else class="text-ch-ink-3">—</span>
							</td>
							<td class="px-2 py-1.5 text-ch-ink-2">{{ form.question_remarks[index] }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<p v-if="form.remarks" class="rounded-4 bg-ch-subtle px-3 py-2 text-ch-ink"><span class="text-ch-ink-3">Remarks:</span> {{ form.remarks }}</p>
		</div>
		<p v-else-if="failed" class="py-8 text-center text-[13px] text-ch-red-ink">This review could not be loaded.</p>
		<div v-else class="flex justify-center py-10"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Open form" icon-left="lucide-external-link" :route="`/pms/reviews/${encodeURIComponent(review?.name || '')}`" />
				<Button variant="solid" label="Close" @click="emit('close')" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog, LoadingIndicator } from "frappe-ui"
import RatingStars from "@/components/RatingStars.vue"
import { getReviewForm, type ReviewForm, type ReviewRow } from "@/data/pmsReview"
import { formatDateShort, formatNumber } from "@/utils/format"

/** One review to read without leaving the list: each question with its rating and remark. */
const props = defineProps<{ review: ReviewRow | null }>()
const emit = defineEmits<{ close: [] }>()

const form = ref<ReviewForm | null>(null)
const failed = ref(false)
const given = computed(() => form.value?.status === "Completed")
const facts = computed<{ label: string; value: string; id?: string; stars?: number }[]>(() => {
	const { review } = props
	if (!review || !form.value) return []
	const rating = given.value ? review.average_rating || 0 : 0
	return [
		{ label: "Reviewer", value: form.value.reviewer_name, id: review.reviewer },
		{ label: "Reviewee", value: form.value.reviewee_name, id: review.reviewee },
		{ label: "Relationship", value: form.value.relationship_type === "Peers" ? "Peer" : form.value.relationship_type },
		{ label: "Review date", value: given.value && form.value.review_date ? formatDateShort(form.value.review_date) : "Pending" },
		{ label: "Avg rating", value: given.value ? `(${formatNumber(rating, 1)})` : "—", stars: rating || undefined },
		{ label: "Score", value: given.value ? formatNumber(review.rating_score ?? 0) : "—" },
	]
})
watch(
	() => props.review?.name,
	async (allocation) => {
		form.value = null
		failed.value = false
		if (!allocation) return
		try {
			const loaded = await getReviewForm(allocation)
			// Another review may have been opened meanwhile
			if (props.review?.name === allocation) form.value = loaded
		} catch {
			failed.value = props.review?.name === allocation
		}
	}
)
</script>
