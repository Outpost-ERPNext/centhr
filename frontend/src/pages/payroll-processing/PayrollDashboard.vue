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
			<Button icon-left="lucide-rotate-ccw" label="Refresh" :loading="busy" :disabled="busy || !ready" @click="refresh" />
		</template>
	</PageHeader>

	<!-- One scroll area: every tab has cards and filters above its table -->
	<div v-if="!ready" class="flex flex-1 justify-center py-12"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
	<div v-else class="palette-scope min-h-0 flex-1 overflow-y-auto">
		<div class="flex flex-wrap items-center gap-2 px-5 pt-3">
			<div class="w-56">
				<FilterLink v-model="state.company" doctype="Company" placeholder="All companies" />
			</div>
			<PayrollCycleNav :key="cycleKey" show-rule anchor="month" :company="state.company" :from="state.from" :to="state.to" @update:from="state.from = $event" @update:to="state.to = $event" />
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

		<!-- One instance per tab; Refresh reloads it through REFRESH rather than building it again -->
		<KeepAlive :max="TABS.length">
			<component :is="TAB_COMPONENTS[tab]" :key="tab" v-bind="tabProps" />
		</KeepAlive>
	</div>

	<EmployeeQuickView :employee="quickView" :from="state.from" :to="state.to" @close="quickView = null" @changed="refresh" />
	<PayrollSettingsDialog v-if="state.company" v-model:open="settingsOpen" :company="state.company" :from="state.from" :to="state.to" @saved="onSettingsSaved" />
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, provide, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { Button, LoadingIndicator } from "frappe-ui"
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
import {
	DASHBOARD,
	OPEN_EMPLOYEE,
	REFRESH,
	TABS,
	getAuditIssueCount,
	getDashboardDefaults,
	getTabCounts,
	type TabCounts,
	type TabKey,
} from "@/data/payrollDashboard"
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
// Company, cycle and the Employees tab's filters; the tabs all read company and cycle from here.
// The page always opens on the current cycle: only a link or Back brings another one.
const overview = useSalaryOverview("payroll", { rememberCycle: false })
const { state, rows } = overview

// A fresh visit without a company opens on the user's default company (or their only one), so the cycle
// follows its pay cycle; "All companies" stays selectable. A link with dates keeps what it says.
const ready = ref(!!(state.company || route.query.company || route.query.from))
if (!ready.value) {
	getDashboardDefaults()
		.catch(() => null)
		.then((defaults) => {
			if (defaults?.company && !state.company) state.company = defaults.company
		})
		.finally(() => (ready.value = true))
}

const tab = ref<TabKey>(TABS.some((t) => t.key === route.query.tab) ? (route.query.tab as TabKey) : "audit")
watch(tab, (value) => router.replace({ query: { ...route.query, tab: value } }))

// Refresh reloads the open tab, the employees and the badges; the button waits for them
const refreshSignal = ref(0)
const pollSignal = ref(0)
const pending = ref(0)
function track(load: Promise<unknown>) {
	pending.value++
	load.catch(() => undefined).finally(() => pending.value--)
}
provide(REFRESH, { signal: refreshSignal, poll: pollSignal, track })
const busy = computed(() => pending.value > 0 || overview.loading.value)
function refresh() {
	refreshSignal.value++
	track(overview.load())
	track(loadCounts())
	track(loadAuditCount())
}

// What the badges of the audit, advances and compliance tabs count
const auditIssues = ref<number | null>(null)
const counts = ref<TabCounts | null>(null)
let countsRequest = 0
let countsScope = ""
async function loadCounts() {
	if (!state.from || !state.to) return
	const id = ++countsRequest
	const scope = [state.company, state.from, state.to].join("|")
	const result = await getTabCounts({ company: state.company, from: state.from, to: state.to }).catch(() => undefined)
	if (id !== countsRequest) return
	// A failed poll keeps the counts it had and tries again, rather than taking the queue for done
	if (result === undefined && scope === countsScope && counts.value?.queued_runs) return schedulePoll()
	// A badge is a hint: a user who may not read advances or the ledger simply gets none
	countsScope = scope
	counts.value = result ?? null
}
watch(() => [state.company, state.from, state.to], loadCounts, { immediate: true })

// Until the Audit tab has loaded, the badge asks the server for the audit's count; the tab keeps it up to date after
const auditTabLoaded = ref(false)
let auditRequest = 0
async function loadAuditCount() {
	if (auditTabLoaded.value || tab.value === "audit" || !state.from || !state.to) return
	const id = ++auditRequest
	const count = await getAuditIssueCount({ company: state.company, from: state.from, to: state.to }).catch(() => null)
	if (id === auditRequest && !auditTabLoaded.value) auditIssues.value = count
}
watch(() => [state.company, state.from, state.to], loadAuditCount, { immediate: true })

// While a payroll entry of the cycle is queued, the employees and badges are fetched again every few
// seconds, whatever tab is open, and the open tab may follow the queue through `poll`; once none is
// left, the tabs reload to show the new slips
const POLL_MS = 3000
let pollTimer: ReturnType<typeof setTimeout> | undefined
function schedulePoll() {
	clearTimeout(pollTimer)
	pollTimer = setTimeout(() => {
		pollSignal.value++
		overview.load()
		loadCounts()
	}, POLL_MS)
}
watch(counts, (now, before) => {
	clearTimeout(pollTimer)
	if (now?.queued_runs) schedulePoll()
	else if (before?.queued_runs) {
		refreshSignal.value++
		overview.load()
	}
})
onBeforeUnmount(() => clearTimeout(pollTimer))

// The employee whose quick view is open; every tab opens it from an employee's name
const quickView = ref<string | null>(null)
provide(OPEN_EMPLOYEE, (employee) => (quickView.value = employee))

const settingsOpen = ref(false)
provide(DASHBOARD, {
	setAuditIssues: (count) => {
		auditTabLoaded.value = true
		auditIssues.value = count
	},
	reloadCounts: loadCounts,
	openSettings: () => (settingsOpen.value = true),
	openTab: (key) => (tab.value = key),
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
