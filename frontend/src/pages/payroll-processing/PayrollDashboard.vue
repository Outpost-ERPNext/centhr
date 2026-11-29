<template>
	<PageHeader :crumbs="[{ label: 'Payroll Dashboard' }]">
		<template #actions>
			<Button
				icon-left="lucide-settings"
				label="Payroll settings"
				:tooltip="state.company ? undefined : 'Choose a company to see its pay cycle settings'"
				:disabled="!state.company"
				@click="settingsOpen = true"
			/>
			<Button icon-left="lucide-rotate-ccw" label="Refresh" @click="refresh" />
		</template>
	</PageHeader>

	<!-- One scroll area: every tab has cards and filters above its table -->
	<div class="min-h-0 flex-1 overflow-y-auto">
		<div class="flex flex-wrap items-center gap-2 px-5 pt-3">
			<div class="w-56">
				<FilterLink v-model="state.company" doctype="Company" placeholder="All companies" />
			</div>
			<PayrollCycleNav :key="cycleKey" show-rule :company="state.company" :from="state.from" :to="state.to" @update:from="state.from = $event" @update:to="state.to = $event" />
			<span v-if="state.from" class="flex items-center gap-1.5 rounded-full bg-ch-subtle px-3 py-1 text-[12px] text-ch-ink-3">
				<span class="lucide-calendar-days size-3.5" aria-hidden="true" />
				Cycle <b class="tabular-nums text-ch-ink">{{ formatDateShort(state.from) }} → {{ formatDateShort(state.to) }}</b>
			</span>
		</div>

		<nav class="sticky top-0 z-[2] mt-2 flex gap-1 overflow-x-auto border-b border-ch-line bg-ch-bg px-5" role="tablist" aria-label="Payroll dashboard">
			<button
				v-for="t in tabs"
				:key="t.key"
				type="button"
				role="tab"
				:aria-selected="tab === t.key"
				class="-mb-px flex h-11 shrink-0 items-center gap-1.5 border-b-2 px-2 text-[13.5px] transition-colors"
				:class="tab === t.key ? 'border-ch-primary font-medium text-ch-ink' : 'border-transparent text-ch-ink-3 hover:text-ch-ink'"
				@click="tab = t.key"
			>
				<span class="size-4 shrink-0" :class="t.icon" aria-hidden="true" />
				{{ t.label }}
				<span
					v-if="t.badge"
					class="flex h-[18px] items-center gap-1 rounded-full px-1.5 text-[11.5px] font-medium tabular-nums"
					:class="t.badge.tone ? `bg-ch-${t.badge.tone}-bg text-ch-${t.badge.tone}-ink` : 'bg-ch-subtle text-ch-ink-2'"
					:title="t.badge.title"
				>
					<span v-if="t.badge.icon" class="size-3" :class="t.badge.icon" aria-hidden="true" />
					{{ t.badge.text }}
				</span>
			</button>
		</nav>

		<KeepAlive>
			<component :is="TAB_COMPONENTS[tab]" :key="`${tab}-${refreshKey}`" v-bind="tabProps" />
		</KeepAlive>
	</div>

	<EmployeeQuickView :employee="quickView" :from="state.from" :to="state.to" @close="quickView = null" />
	<PayrollSettingsDialog v-if="state.company" v-model:open="settingsOpen" :company="state.company" @saved="onSettingsSaved" />
</template>

<script setup lang="ts">
import { computed, provide, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { Button } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import EmployeeQuickView from "@/components/EmployeeQuickView.vue"
import FilterLink from "@/components/FilterLink.vue"
import PayrollCycleNav from "@/components/PayrollCycleNav.vue"
import AuditTab from "./dashboard/AuditTab.vue"
import EmployeesTab from "./dashboard/EmployeesTab.vue"
import AttendanceTab from "./dashboard/AttendanceTab.vue"
import ProcessingTab from "./dashboard/ProcessingTab.vue"
import AnalyticsTab from "./dashboard/AnalyticsTab.vue"
import AdvancesTab from "./dashboard/AdvancesTab.vue"
import ReportsTab from "./dashboard/ReportsTab.vue"
import ComplianceTab from "./dashboard/ComplianceTab.vue"
import PayrollSettingsDialog from "./PayrollSettingsDialog.vue"
import { DASHBOARD, OPEN_EMPLOYEE, TABS, getTabCounts, type TabCounts, type TabKey } from "@/data/payrollDashboard"
import { useSalaryOverview } from "@/data/useSalaryOverview"
import { formatDateShort } from "@/utils/format"
import type { Tone } from "@/utils/status"

const TAB_COMPONENTS: Record<TabKey, any> = {
	audit: AuditTab,
	employees: EmployeesTab,
	attendance: AttendanceTab,
	processing: ProcessingTab,
	analytics: AnalyticsTab,
	advances: AdvancesTab,
	reports: ReportsTab,
	compliance: ComplianceTab,
}

const route = useRoute()
const router = useRouter()
// Company, cycle and the Employees tab's filters; the tabs all read company and cycle from here
const overview = useSalaryOverview("payroll")
const { state, rows } = overview

const tab = ref<TabKey>(TABS.some((t) => t.key === route.query.tab) ? (route.query.tab as TabKey) : "audit")
watch(tab, (value) => router.replace({ query: { ...route.query, tab: value } }))

// A refresh rebuilds the open tab, so it loads again
const refreshKey = ref(0)
function refresh() {
	refreshKey.value++
	overview.load()
	loadCounts()
}

// What the badges of the audit, advances and compliance tabs count
const auditIssues = ref<number | null>(null)
const counts = ref<TabCounts | null>(null)
let countsRequest = 0
async function loadCounts() {
	if (!state.from || !state.to) return
	const id = ++countsRequest
	// A badge is a hint: a user who may not read advances or the ledger simply gets none
	const result = await getTabCounts({ company: state.company, from: state.from, to: state.to }).catch(() => null)
	if (id === countsRequest) counts.value = result
}
watch(() => [state.company, state.from, state.to], loadCounts, { immediate: true })

// The employee whose quick view is open; every tab opens it from an employee's name
const quickView = ref<string | null>(null)
provide(OPEN_EMPLOYEE, (employee) => (quickView.value = employee))

const settingsOpen = ref(false)
provide(DASHBOARD, {
	setAuditIssues: (count) => (auditIssues.value = count),
	reloadCounts: loadCounts,
	openSettings: () => (settingsOpen.value = true),
})
const cycleKey = ref(0)
/** A new cycle start day changes every cycle, so the picker starts again at the company's current one. */
function onSettingsSaved() {
	state.from = state.to = ""
	cycleKey.value++
}

const tabProps = computed(() => ({
	scope: state,
	...(tab.value === "employees" ? { overview } : {}),
	// Processing changes slips, so the employees' payroll status reloads after it
	...(tab.value === "processing" ? { employees: rows.value, onChanged: overview.load } : {}),
}))
interface Badge {
	text: string | number
	tone?: Tone
	icon?: string
	title?: string
}
const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`
/** A count next to a tab's name; coloured where it asks for attention. A tab with nothing to say gets none. */
const badges = computed<Partial<Record<TabKey, Badge | null>>>(() => {
	const active = rows.value.filter((r) => r.status === "Active").length
	const slips = rows.value.filter((r) => r.salary_slip).length
	const issues = auditIssues.value
	const { advances = 0, overdue = 0, due_soon: dueSoon = 0 } = counts.value || {}
	return {
		audit:
			issues === null
				? null
				: issues
					? { text: plural(issues, "issue"), tone: "amber", title: `${plural(issues, "check")} of the audit found something` }
					: { text: "Clear", tone: "green", icon: "lucide-check", title: "Every check of the audit passed" },
		employees: active ? { text: active, title: `${plural(active, "active employee")}` } : null,
		processing: slips ? { text: slips, title: `${plural(slips, "salary slip")} in this cycle` } : null,
		advances: advances ? { text: advances, tone: "amber", title: `${plural(advances, "advance")} still to recover` } : null,
		compliance: overdue
			? { text: overdue, tone: "red", title: `${plural(overdue, "obligation")} past the deadline` }
			: dueSoon
				? { text: dueSoon, tone: "amber", title: `${plural(dueSoon, "obligation")} due within a week` }
				: null,
	}
})
const tabs = computed(() => TABS.map((t) => ({ ...t, badge: badges.value[t.key] })))
</script>
