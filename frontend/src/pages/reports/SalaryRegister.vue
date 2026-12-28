<template>
	<ReportPage
		report="Salary Register"
		:filters="filters"
		:mobile-columns="['employee_name', 'start_date', 'end_date', 'net_pay']"
		auto-run
		@open="(row) => router.push(routeFor('Salary Slip', row.salary_slip_id)!)"
	>
		<FilterLink v-model="filters.company" doctype="Company" placeholder="Company" />
		<ReportDate v-model="filters.from_date" label="From" />
		<ReportDate v-model="filters.to_date" label="To" />
		<FilterLink v-model="filters.department" doctype="Department" placeholder="Department" :filters="ofCompany" />
		<FilterLink v-model="filters.employee" doctype="Employee" placeholder="Employee" :filters="ofCompany" />
		<FilterLink v-model="filters.designation" doctype="Designation" placeholder="Designation" />
		<FilterLink v-model="filters.branch" doctype="Branch" placeholder="Branch" />
		<FilterLink v-model="filters.currency" doctype="Currency" placeholder="Company currency" />
		<FilterSelect v-model="filters.docstatus" :options="['Draft', 'Submitted', 'Cancelled']" placeholder="Document status" />
		<Checkbox
			:model-value="!!filters.show_employer_contributions"
			label="Employer contributions"
			@update:model-value="filters.show_employer_contributions = $event ? 1 : 0"
		/>
	</ReportPage>
</template>

<script setup lang="ts">
import { computed, reactive, watch } from "vue"
import { useRouter } from "vue-router"
import { Checkbox } from "frappe-ui"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import { lockedCompany } from "@/data/session"
import { parseDate, today, toISODate } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import ReportDate from "./ReportDate.vue"
import ReportPage from "./ReportPage.vue"

const router = useRouter()
const filters = reactive({
	company: lockedCompany() || "",
	from_date: monthBefore(today()),
	to_date: today(),
	department: "",
	employee: "",
	designation: "",
	branch: "",
	currency: "",
	docstatus: "Submitted",
	show_employer_contributions: 0,
})
const ofCompany = computed(() => (filters.company ? { company: filters.company } : undefined))
watch(
	() => filters.company,
	() => (filters.department = filters.employee = "")
)

/** The same day a month earlier, or the last day of a shorter month. */
function monthBefore(value: string) {
	const date = parseDate(value)!
	const lastDay = new Date(date.getFullYear(), date.getMonth(), 0)
	return toISODate(new Date(lastDay.getFullYear(), lastDay.getMonth(), Math.min(date.getDate(), lastDay.getDate())))
}
</script>
