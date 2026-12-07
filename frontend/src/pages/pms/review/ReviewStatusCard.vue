<template>
	<section class="flex min-w-0 flex-col overflow-hidden rounded-5 border border-ch-line bg-ch-surface">
		<header class="flex items-center gap-2 border-b border-ch-line bg-ch-subtle px-4 py-2.5">
			<h3 class="min-w-0 flex-1 truncate text-[14px] font-medium text-ch-ink">
				<RouterLink :to="routeFor('Employee', reviewee)!" class="underline-offset-2 hover:underline">{{ reviewee }}</RouterLink>
				– {{ revieweeName }}
			</h3>
			<span class="shrink-0 text-[12.5px] tabular-nums text-ch-ink-3">{{ given }} of {{ rows.length }} in</span>
		</header>
		<div class="overflow-x-auto">
			<table class="w-full min-w-[640px] text-left text-[13px]">
				<thead class="text-[12px] text-ch-ink-3">
					<tr>
						<th class="px-3 py-2 font-normal">Form No.</th>
						<th class="px-3 py-2 font-normal">Reviewer</th>
						<th class="px-3 py-2 font-normal">Reviews as</th>
						<th class="px-3 py-2 font-normal">Status</th>
						<th class="px-3 py-2 font-normal">Rating</th>
						<th class="px-3 py-2 text-right font-normal">Rating Score</th>
						<th class="px-3 py-2 font-normal"><span class="sr-only">Action</span></th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="row in rows" :key="row.name" class="border-t border-ch-line">
						<td class="max-w-[170px] break-all px-3 py-2 text-[12px] text-ch-ink-3">{{ row.name }}</td>
						<td class="px-3 py-2 text-ch-ink">{{ row.reviewer_name }}</td>
						<td class="whitespace-nowrap px-3 py-2 text-ch-ink-2">{{ row.relationship_type === "Peers" ? "Peer" : row.relationship_type }}</td>
						<td class="px-3 py-2">
							<StatusBadge pill :tone="done(row) ? 'green' : 'amber'" :status="done(row) ? 'Submitted' : 'Pending'" />
						</td>
						<td class="whitespace-nowrap px-3 py-2">
							<RatingStars v-if="done(row)" readonly :model-value="row.average_rating ?? 0" :size="17" />
						</td>
						<td class="px-3 py-2 text-right tabular-nums text-ch-ink">{{ done(row) ? `${formatNumber(row.rating_score ?? 0)}%` : "" }}</td>
						<td class="px-3 py-2 text-right">
							<Button v-if="done(row)" size="sm" label="View" :route="`/pms/reviews/${encodeURIComponent(row.name)}`" />
						</td>
					</tr>
				</tbody>
			</table>
		</div>
	</section>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { Button } from "frappe-ui"
import RatingStars from "@/components/RatingStars.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import type { ReviewRow } from "@/data/pmsReview"
import { formatNumber } from "@/utils/format"
import { routeFor } from "@/utils/routes"

/** The reviews asked for one employee, as Form Submission Status shows them. */
const props = defineProps<{ reviewee: string; revieweeName: string; rows: ReviewRow[] }>()

const done = (row: ReviewRow) => row.status === "Completed"
const given = computed(() => props.rows.filter(done).length)
</script>
