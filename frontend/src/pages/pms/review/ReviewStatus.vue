<template>
	<PageHeader :crumbs="[{ label: 'Form Submission Status' }]">
		<template #actions>
			<Button icon-left="lucide-rotate-ccw" label="Refresh" :disabled="!ready" @click="load" />
		</template>
	</PageHeader>

	<div class="flex min-h-0 flex-1 flex-col overflow-y-auto">
		<QuarterScopeBar v-model="scope" />

		<div class="grid grid-cols-2 gap-2 px-5 lg:grid-cols-4">
			<StatCard compact label="Employees reviewed" :value="formatNumber(people.length)" :loading="loading" />
			<StatCard compact label="Reviews asked for" :value="formatNumber(rows.length)" :loading="loading" />
			<StatCard compact label="Submitted" :value="formatNumber(count('Completed'))" tone="green" :active="status === 'Completed'" :loading="loading" clickable @click="toggleStatus('Completed')" />
			<StatCard compact label="Pending" :value="formatNumber(count('Pending'))" tone="amber" :active="status === 'Pending'" :loading="loading" clickable @click="toggleStatus('Pending')" />
		</div>

		<FilterBar v-model:search="search" :total="shown.length" :active="!!search || !!status" search-placeholder="Search employee, reviewer, department" noun="employee" @clear="clearFilters">
			<Button size="sm" :label="allOpen ? 'Collapse all' : 'Expand all'" :disabled="!shown.length" @click="toggleAll" />
		</FilterBar>

		<div class="px-5 pb-6">
			<div v-if="loading && !rows.length" class="flex justify-center py-16"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
			<p v-else-if="error" class="py-16 text-center text-sm text-ch-red-ink">{{ error }}</p>
			<div v-else-if="!shown.length" class="flex flex-col items-center gap-3 py-16 text-center">
				<span class="lucide-clipboard-check size-6 text-ch-ink-4" />
				<p class="text-sm text-ch-ink-2">{{ rows.length ? "No employees match these filters" : "No reviews asked for in this quarter yet" }}</p>
				<Button v-if="search || status" label="Clear filters" @click="clearFilters" />
			</div>
			<div v-else class="overflow-x-auto rounded-5 border border-ch-line bg-ch-surface">
				<table class="w-full min-w-[920px] text-left text-[13px]">
					<thead class="bg-ch-subtle text-[12.5px] text-ch-ink-3">
						<tr>
							<th class="w-8 py-1.5 pl-2 font-normal"><span class="sr-only">Details</span></th>
							<th v-for="column in COLUMNS" :key="column.label" class="px-2 py-1.5 font-normal" :class="column.class">{{ column.label }}</th>
						</tr>
					</thead>
					<tbody>
						<ReviewStatusRow v-for="person in shown" :key="person.reviewee" :person="person" :open="open.has(person.reviewee)" @toggle="toggle(person.reviewee)" @view="(review) => (quickView = review)" />
					</tbody>
				</table>
			</div>
		</div>
	</div>

	<ReviewQuickView :review="quickView" @close="quickView = null" />
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue"
import { Button, LoadingIndicator } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import FilterBar from "@/components/FilterBar.vue"
import StatCard from "@/components/StatCard.vue"
import QuarterScopeBar from "./QuarterScopeBar.vue"
import ReviewQuickView from "./ReviewQuickView.vue"
import ReviewStatusRow, { type ReviewedPerson } from "./ReviewStatusRow.vue"
import { getReviewStatus, type QuarterScope, type ReviewRow } from "@/data/pmsReview"
import { formatNumber } from "@/utils/format"

const scope = ref<QuarterScope>({ fiscalYear: "", quarter: "", company: "", department: "" })
const ready = computed(() => !!scope.value.fiscalYear && !!scope.value.quarter)

const rows = ref<ReviewRow[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const search = ref("")
const status = ref("")
let requestId = 0

async function load() {
	if (!ready.value) return
	const id = ++requestId
	loading.value = true
	error.value = null
	try {
		const data = await getReviewStatus(scope.value)
		if (id === requestId) rows.value = data
	} catch (e: any) {
		if (id === requestId) error.value = e?.messages?.[0] || "Could not load the reviews"
	} finally {
		if (id === requestId) loading.value = false
	}
}
watch(scope, load, { deep: true })

const count = (value: string) => rows.value.filter((row) => row.status === value).length
/** One per employee reviewed, with all their reviews; the rows come sorted by department and name. */
const people = computed(() => {
	const found = new Map<string, ReviewedPerson>()
	for (const row of rows.value) {
		if (!found.has(row.reviewee)) {
			found.set(row.reviewee, {
				reviewee: row.reviewee,
				name: row.reviewee_name,
				department: row.department,
				designation: row.designation || null,
				score: row.reviewee_score ?? null,
				reviews: [],
			})
		}
		found.get(row.reviewee)!.reviews.push(row)
	}
	return [...found.values()]
})
// A match on one review shows the employee with all of them, so the ratings on the line stay true
const shown = computed(() => {
	const text = search.value.trim().toLowerCase()
	return people.value.filter(
		(person) =>
			(!status.value || person.reviews.some((row) => row.status === status.value)) &&
			(!text ||
				[person.name, person.reviewee, person.department, person.designation, ...person.reviews.map((row) => row.reviewer_name)].join(" ").toLowerCase().includes(text))
	)
})

const open = reactive(new Set<string>())
const quickView = ref<ReviewRow | null>(null)
function toggle(employee: string) {
	if (!open.delete(employee)) open.add(employee)
}
const allOpen = computed(() => shown.value.length > 0 && shown.value.every((person) => open.has(person.reviewee)))
function toggleAll() {
	const close = allOpen.value
	for (const person of shown.value) {
		if (close) open.delete(person.reviewee)
		else open.add(person.reviewee)
	}
}

function toggleStatus(value: string) {
	status.value = status.value === value ? "" : value
}
function clearFilters() {
	search.value = ""
	status.value = ""
}

const COLUMNS = [
	{ label: "Employee" },
	{ label: "Department" },
	{ label: "Designation" },
	{ label: "Line manager rating" },
	{ label: "Peer rating" },
	{ label: "Reviews in", class: "text-right" },
	{ label: "360 score", class: "pr-4 text-right" },
]
</script>
