<template>
	<div class="flex flex-wrap items-center gap-2 px-5 pb-2 pt-2.5">
		<FilterLink :model-value="filters.company" doctype="Company" placeholder="All companies" all-label="All companies" @update:model-value="setCompany" />
		<FilterLink
			:model-value="filters.department"
			doctype="Department"
			placeholder="All Departments"
			all-label="All Departments"
			:filters="filters.company ? { company: filters.company, is_group: 0 } : { is_group: 0 }"
			@update:model-value="setDepartment"
		/>
		<FilterSelect :model-value="filters.designation" :options="options.designations" placeholder="Designations" searchable @update:model-value="setDesignation" />
		<FilterSelect :model-value="filters.employee" :options="options.employees" placeholder="Employees" searchable @update:model-value="set({ employee: $event })" />
		<FilterLink :model-value="filters.fiscalYear" doctype="Fiscal Year" placeholder="Fiscal year" :clearable="false" @update:model-value="set({ fiscalYear: $event })" />
		<div v-if="withView" class="w-[calc(50%-4px)] sm:w-32">
			<Select :model-value="filters.view" :options="VIEWS" size="sm" aria-label="View" @update:model-value="set({ view: $event as View })" />
		</div>
		<div class="w-[calc(50%-4px)] sm:w-36">
			<Select
				v-if="filters.view === 'Quarterly'"
				:model-value="filters.quarter"
				:options="Object.keys(QUARTERS)"
				size="sm"
				aria-label="Quarter"
				@update:model-value="set({ quarter: $event as string })"
			/>
			<Select v-else :model-value="filters.month" :options="MONTH_OPTIONS" size="sm" aria-label="Month" @update:model-value="set({ month: $event as string })" />
		</div>
		<Button v-if="narrowed" size="sm" variant="ghost" icon-left="lucide-x" label="Clear filters" @click="clear" />
	</div>
</template>

<script setup lang="ts">
import { computed, reactive, watch } from "vue"
import { Button, Select } from "frappe-ui"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import { getPmsFilterOptions, MONTHS, type DashboardFilters, type FilterOptions } from "@/data/pms"
import { QUARTERS } from "@/data/pmsReview"

type View = DashboardFilters["view"]

const VIEWS: View[] = ["Monthly", "Quarterly"]
const MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
const MONTH_OPTIONS = MONTHS.map((month, index) => ({ label: MONTH_NAMES[index], value: month }))

/** The filters above a PMS dashboard. A change takes effect at once; there is no Apply button.
 * The designations and employees offered are those of the chosen department. */
const filters = defineModel<DashboardFilters>({ required: true })
defineProps<{ /** Offer Monthly or Quarterly; without it the dashboard is monthly. */ withView?: boolean }>()

const options = reactive<FilterOptions>({ designations: [], employees: [] })
let request = 0
async function loadOptions() {
	const id = ++request
	const loaded = await getPmsFilterOptions(filters.value)
	// A slower answer for filters chosen earlier must not replace the current options
	if (id === request) Object.assign(options, loaded)
}
watch(() => [filters.value.company, filters.value.department, filters.value.designation], loadOptions, { immediate: true })

function set(values: Partial<DashboardFilters>) {
	filters.value = { ...filters.value, ...values }
}

// A department belongs to one company, and a designation and an employee are chosen within a department
const setCompany = (company: string) => set({ company, department: "", designation: "", employee: "" })
const setDepartment = (department: string) => set({ department, designation: "", employee: "" })
const setDesignation = (designation: string) => set({ designation, employee: "" })

// Clearing keeps the period: it is what the dashboard is about, not a filter on who is in it
const narrowed = computed(() => Boolean(filters.value.company || filters.value.department || filters.value.designation || filters.value.employee))
const clear = () => set({ company: "", department: "", designation: "", employee: "" })
</script>
