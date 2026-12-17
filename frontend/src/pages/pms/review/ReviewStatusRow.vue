<template>
	<tr class="cursor-pointer border-t border-ch-line hover:bg-ch-hover" :class="{ 'bg-ch-subtle': open }" @click="emit('toggle')">
		<td class="py-1.5 pl-2">
			<button type="button" class="flex size-5 items-center justify-center rounded-2" :aria-expanded="open" :aria-label="`Reviews of ${person.name}`" @click.stop="emit('toggle')">
				<span class="lucide-chevron-right size-4 text-ch-ink-3 transition-transform" :class="{ 'rotate-90': open }" />
			</button>
		</td>
		<td class="whitespace-nowrap px-2 py-1.5">
			<RouterLink :to="routeFor('Employee', person.reviewee)!" class="font-medium text-ch-ink hover:text-ch-primary hover:underline" @click.stop>{{ person.name }}</RouterLink>
			<span class="ml-1.5 text-[12px] text-ch-ink-3">{{ person.reviewee }}</span>
		</td>
		<td class="max-w-[180px] truncate px-2 py-1.5 text-ch-ink-2" :title="person.department || undefined">{{ person.department || "—" }}</td>
		<td class="max-w-[180px] truncate px-2 py-1.5 text-ch-ink-2" :title="person.designation || undefined">{{ person.designation || "—" }}</td>
		<td v-for="kind in ratings" :key="kind.label" class="whitespace-nowrap px-2 py-1.5">
			<template v-if="kind.average !== null">
				<RatingStars readonly :model-value="kind.average" :size="14" />
				<span class="ml-1.5 tabular-nums text-ch-ink">{{ formatNumber(kind.average, 1) }}</span>
				<span v-if="kind.given < kind.asked" class="ml-1 text-[12px] text-ch-ink-3">{{ kind.given }} of {{ kind.asked }}</span>
			</template>
			<span v-else :class="kind.asked ? 'text-ch-amber-ink' : 'text-ch-ink-3'">{{ kind.asked ? "Pending" : "Not asked" }}</span>
		</td>
		<td class="px-2 py-1.5 text-right tabular-nums" :class="given < person.reviews.length ? 'text-ch-amber-ink' : 'text-ch-green-ink'">{{ given }} of {{ person.reviews.length }}</td>
		<td class="py-1.5 pl-2 pr-4 text-right font-semibold tabular-nums text-ch-ink">{{ person.score === null ? "—" : `${formatNumber(person.score, 2)}%` }}</td>
	</tr>
	<tr v-if="open" class="bg-ch-subtle">
		<td />
		<td colspan="7" class="pb-2 pl-2 pr-4">
			<table class="w-full text-[12.5px]">
				<tbody>
					<tr v-for="row in person.reviews" :key="row.name" class="border-t border-ch-line">
						<td class="w-[22%] py-1 pr-2 text-ch-ink">{{ row.reviewer_name }}</td>
						<td class="w-[12%] py-1 pr-2 text-ch-ink-2">{{ row.relationship_type === "Peers" ? "Peer" : row.relationship_type }}</td>
						<td class="w-[12%] py-1 pr-2"><StatusBadge pill :tone="done(row) ? 'green' : 'amber'" :status="done(row) ? 'Submitted' : 'Pending'" /></td>
						<td class="whitespace-nowrap py-1 pr-2"><RatingStars v-if="done(row)" readonly :model-value="row.average_rating ?? 0" :size="14" /></td>
						<td class="py-1 pr-2 text-right tabular-nums text-ch-ink">{{ done(row) ? `${formatNumber(row.rating_score ?? 0)}%` : "" }}</td>
						<td class="py-1 pr-2 text-right">
							<RouterLink :to="formRoute(row)" class="whitespace-nowrap text-[12px] text-ch-blue-ink underline underline-offset-2" title="Open the form">{{ row.name }}</RouterLink>
						</td>
						<td class="w-[90px] py-1 text-right"><Button size="sm" icon-left="lucide-eye" label="View" @click="emit('view', row)" /></td>
					</tr>
				</tbody>
			</table>
		</td>
	</tr>
</template>

<script lang="ts">
import type { ReviewRow } from "@/data/pmsReview"

export interface ReviewedPerson {
	reviewee: string
	name: string
	department: string | null
	designation: string | null
	/** Their 360 score so far. */
	score: number | null
	reviews: ReviewRow[]
}
</script>

<script setup lang="ts">
import { computed } from "vue"
import { Button } from "frappe-ui"
import RatingStars from "@/components/RatingStars.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { formatNumber } from "@/utils/format"
import { routeFor } from "@/utils/routes"

/** One employee of Form Submission Status on one line, and their reviews under it when open. */
const props = defineProps<{ person: ReviewedPerson; open: boolean }>()
const emit = defineEmits<{ toggle: []; view: [review: ReviewRow] }>()

const done = (row: ReviewRow) => row.status === "Completed"
const given = computed(() => props.person.reviews.filter(done).length)
const formRoute = (row: ReviewRow) => `/pms/reviews/${encodeURIComponent(row.name)}`

/** The average stars of the line manager and of the peers. */
const ratings = computed(() =>
	[
		{ label: "Line manager", rows: props.person.reviews.filter((row) => row.relationship_type !== "Peers") },
		{ label: "Peers", rows: props.person.reviews.filter((row) => row.relationship_type === "Peers") },
	].map(({ label, rows }) => {
		const submitted = rows.filter(done)
		const total = submitted.reduce((sum, row) => sum + (row.average_rating || 0), 0)
		return { label, asked: rows.length, given: submitted.length, average: submitted.length ? total / submitted.length : null }
	})
)
</script>
