<template>
	<ReportPage
		report="Employee Leave Balance"
		:filters="filters"
		:mobile-columns="['employee', 'employee_name', 'closing_balance']"
		@open="(row) => router.push(routeFor('Employee', row.employee)!)"
	>
		<FilterLink v-model="filters.company" doctype="Company" placeholder="Company" />
		<ReportDate v-model="filters.from_date" label="From" />
		<ReportDate v-model="filters.to_date" label="To" />
		<FilterLink v-model="filters.department" doctype="Department" placeholder="Department" :filters="ofCompany" />
		<FilterLink v-model="filters.employee" doctype="Employee" placeholder="Employee" :filters="ofCompany" />
		<FilterSelect v-model="filters.employee_status" :options="['Active', 'Inactive', 'Suspended', 'Left']" placeholder="Employee status" />
	</ReportPage>
</template>

<script setup lang="ts">
import { computed, reactive, watch } from "vue"
import { useRouter } from "vue-router"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import { api } from "@/data/api"
import { lockedCompany } from "@/data/session"
import { today } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import ReportDate from "./ReportDate.vue"
import ReportPage from "./ReportPage.vue"

const router = useRouter()
const year = today().slice(0, 4)
const filters = reactive({
	company: lockedCompany() || "",
	from_date: `${year}-01-01`,
	to_date: `${year}-12-31`,
	department: "",
	employee: "",
	employee_status: "Active",
	// The leave type on every row, so that the rows can be sorted and searched
	consolidate_leave_types: 0,
})
const ofCompany = computed(() => (filters.company ? { company: filters.company } : undefined))

watch(
	() => filters.company,
	(company, before) => {
		if (before) filters.department = filters.employee = ""
		if (company) setLeavePeriod(company)
	},
	{ immediate: true }
)

/** The report opens on the company's active leave period, or on the calendar year without one. */
async function setLeavePeriod(company: string) {
	const args = { from_date: today(), to_date: today(), company }
	const periods = await api<{ from_date: string; to_date: string }[] | null>("hrms.hr.utils.get_leave_period", args, { silent: true }).catch(() => null)
	if (!periods?.length || filters.company !== company) return
	filters.from_date = periods[0].from_date
	filters.to_date = periods[0].to_date
}
</script>
