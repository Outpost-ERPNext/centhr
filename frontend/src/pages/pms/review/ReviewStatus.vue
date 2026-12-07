<template>
	<PageHeader :crumbs="[{ label: 'Form Submission Status' }]">
		<template #actions>
			<Button icon-left="lucide-rotate-ccw" label="Refresh" :disabled="!ready" @click="load" />
		</template>
	</PageHeader>

	<div class="flex min-h-0 flex-1 flex-col overflow-y-auto">
		<QuarterScopeBar v-model="scope" />

		<div class="grid grid-cols-3 gap-2 px-5">
			<StatCard label="Reviews asked for" :value="formatNumber(rows.length)" :loading="loading" />
			<StatCard label="Submitted" :value="formatNumber(count('Completed'))" tone="green" :active="status === 'Completed'" :loading="loading" clickable @click="toggleStatus('Completed')" />
			<StatCard label="Pending" :value="formatNumber(count('Pending'))" tone="amber" :active="status === 'Pending'" :loading="loading" clickable @click="toggleStatus('Pending')" />
		</div>

		<FilterBar v-model:search="search" :total="shown.length" :active="!!search || !!status" search-placeholder="Search employee or reviewer" noun="review" @clear="clearFilters" />

		<div class="flex flex-col gap-3 px-5 pb-6">
			<div v-if="loading && !rows.length" class="flex justify-center py-16"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
			<p v-else-if="error" class="py-16 text-center text-sm text-ch-red-ink">{{ error }}</p>
			<div v-else-if="!departments.length" class="flex flex-col items-center gap-3 py-16 text-center">
				<span class="lucide-clipboard-check size-6 text-ch-ink-4" />
				<p class="text-sm text-ch-ink-2">{{ rows.length ? "No reviews match these filters" : "No reviews asked for in this quarter yet" }}</p>
				<Button v-if="search || status" label="Clear filters" @click="clearFilters" />
			</div>
			<CollapsibleSection
				v-for="department in departments"
				:key="department.name"
				:title="department.name"
				:summary="`${department.given} of ${department.total} reviews in`"
				:storage-key="`review-status-${department.name}`"
			>
				<div class="grid grid-cols-1 gap-3 2xl:grid-cols-2">
					<ReviewStatusCard
						v-for="person in department.people"
						:key="person.reviewee"
						:reviewee="person.reviewee"
						:reviewee-name="person.revieweeName"
						:rows="person.rows"
					/>
				</div>
			</CollapsibleSection>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, LoadingIndicator } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import CollapsibleSection from "@/components/CollapsibleSection.vue"
import FilterBar from "@/components/FilterBar.vue"
import StatCard from "@/components/StatCard.vue"
import QuarterScopeBar from "./QuarterScopeBar.vue"
import ReviewStatusCard from "./ReviewStatusCard.vue"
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
const shown = computed(() => {
	const text = search.value.trim().toLowerCase()
	return rows.value.filter(
		(row) => (!status.value || row.status === status.value) && (!text || `${row.reviewee_name} ${row.reviewer_name}`.toLowerCase().includes(text))
	)
})

function toggleStatus(value: string) {
	status.value = status.value === value ? "" : value
}
function clearFilters() {
	search.value = ""
	status.value = ""
}

interface Person {
	reviewee: string
	revieweeName: string
	rows: ReviewRow[]
}

// By department, then a card per employee reviewed; the rows come sorted that way
const departments = computed(() => {
	const groups = new Map<string, Map<string, Person>>()
	for (const row of shown.value) {
		const department = row.department || "No department"
		if (!groups.has(department)) groups.set(department, new Map())
		const people = groups.get(department)!
		if (!people.has(row.reviewee)) people.set(row.reviewee, { reviewee: row.reviewee, revieweeName: row.reviewee_name, rows: [] })
		people.get(row.reviewee)!.rows.push(row)
	}
	return [...groups].map(([name, people]) => {
		const rows = [...people.values()].flatMap((person) => person.rows)
		return { name, people: [...people.values()], total: rows.length, given: rows.filter((row) => row.status === "Completed").length }
	})
})
</script>
