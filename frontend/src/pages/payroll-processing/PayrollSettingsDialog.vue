<template>
	<Dialog v-model:open="open" size="2xl">
		<template #title>
			<div class="flex items-center gap-2.5">
				<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-ch-subtle text-ch-ink-2" aria-hidden="true">
					<span class="lucide-settings size-4" />
				</span>
				<div class="min-w-0">
					<h3 class="truncate text-[16px] font-semibold leading-5 text-ch-ink">Payroll settings and pay cycle</h3>
					<p class="truncate text-[12.5px] text-ch-ink-3">{{ company }}</p>
				</div>
			</div>
		</template>

		<div v-if="settings" class="flex flex-col gap-3 text-[13px]">
			<SettingsSection title="Pay cycle and cut-off dates" icon="lucide-calendar-days">
				<div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
					<FormControl v-model="startDay" type="number" label="Cycle starts on day" required :min="1" :max="28" :disabled="!settings.can_edit" />
					<FormControl :model-value="endDay" label="Cycle ends on day" disabled />
					<FormControl :model-value="settings.frequency" label="Payroll frequency" disabled />
				</div>
				<div v-for="preview in previews" :key="preview.label" class="flex flex-wrap items-center gap-2 rounded-4 bg-ch-subtle px-3 py-2">
					<span class="size-4 shrink-0 text-ch-ink-3" :class="preview.icon" aria-hidden="true" />
					<span class="font-medium text-ch-ink">{{ preview.label }}</span>
					<span class="ml-auto flex items-center gap-2 tabular-nums">
						<span class="rounded-3 bg-ch-surface px-2 py-0.5 font-medium text-ch-ink shadow-ch-xs">{{ formatDateShort(preview.from) }}</span>
						<span class="lucide-arrow-right size-3.5 text-ch-ink-3" aria-hidden="true" />
						<span class="rounded-3 bg-ch-primary px-2 py-0.5 font-medium text-ch-on-primary">{{ formatDateShort(preview.to) }}</span>
					</span>
				</div>
				<p class="text-ch-ink-3">{{ cycleExample }} CentHR runs monthly pay cycles.</p>
			</SettingsSection>

			<SettingsSection title="Payroll cost center" icon="lucide-landmark">
				<LinkField
					v-model="costCenter"
					doctype="Cost Center"
					label="Default payroll cost center"
					size="md"
					:filters="{ company, is_group: 0 }"
					:disabled="!settings.can_edit"
				/>
				<p class="text-ch-ink-3">Payroll of {{ company }} is booked to it. Without one, generating payroll asks for it.</p>
			</SettingsSection>

			<SettingsSection title="Advances and recovery" icon="lucide-hand-coins">
				<template #aside>
					<StatusBadge pill :tone="autoRecover ? 'green' : 'amber'" :status="autoRecover ? 'Enabled' : 'Disabled'" />
				</template>
				<div class="rounded-4 border border-ch-line px-3 py-2.5">
					<Switch
						v-model="autoRecover"
						label="Recover overdue advances in payroll"
						:description="`When payroll is generated, employee advances that are past their due date are deducted from that cycle's salary. ${recoveryComponent}`"
						:disabled="!settings.can_edit"
					/>
				</div>
			</SettingsSection>

			<SettingsSection title="Who can submit salary slips" icon="lucide-user-check">
				<template #aside>
					<StatusBadge pill :tone="submitterRoles.length ? 'blue' : 'gray'" :status="submitterRoles.length ? 'Restricted' : 'Standard permissions'" />
				</template>
				<MultiSelect
					:model-value="submitterRoles"
					:options="roleOptions"
					label="Roles that can submit salary slips"
					placeholder="Anyone allowed to submit Salary Slips"
					:disabled="!settings.can_edit_submitter_roles"
					@update:model-value="(roles) => (submitterRoles = roles.map(String))"
					@update:open="(value: boolean) => value && loadRoles()"
				/>
				<p class="text-ch-ink-3">
					Only these roles can submit salary slips, from this dashboard, a payroll run or Desk. A System Manager always can. Leave empty to let
					the Salary Slip permissions decide. Applies to all companies.
					<template v-if="!settings.can_edit_submitter_roles">Only a System Manager can change it.</template>
				</p>
			</SettingsSection>

			<SettingsSection title="Confidential batches and auto-attendance" icon="lucide-lock">
				<template #aside>
					<Button size="sm" icon-left="lucide-sliders-horizontal" label="Set up rules" @click="rulesOpen = true" />
				</template>
				<p class="text-ch-ink-3">
					A confidential salary structure is paid in its own payroll batch and seen only by its role. A structure with automatic
					attendance has its employees marked Present on unmarked working days.
				</p>
			</SettingsSection>

			<SettingsSection title="How salaries are worked out" icon="lucide-calculator">
				<template #aside>
					<StatusBadge pill tone="amber" status="Applies to all companies" />
					<Button size="sm" icon-left="lucide-external-link" label="Open in Desk" @click="openDesk" />
				</template>
				<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
					<FormControl
						v-model="site.payroll_based_on"
						type="select"
						label="Working days are counted from"
						:options="['Leave', 'Attendance']"
						:disabled="!settings.can_edit"
						description="Leave: every day is paid unless it is unpaid leave. Attendance: only days marked as worked are paid."
					/>
					<FormControl
						v-model="site.consider_unmarked_attendance_as"
						type="select"
						label="A day without attendance counts as"
						:options="['Present', 'Absent']"
						:disabled="!settings.can_edit || site.payroll_based_on !== 'Attendance'"
						description="Used when working days are counted from attendance."
					/>
				</div>
				<div v-for="flag in FLAGS" :key="flag.key" class="rounded-4 border border-ch-line px-3 py-2.5">
					<Switch
						:model-value="!!site[flag.key]"
						:label="flag.label"
						:description="flag.hint"
						:disabled="!settings.can_edit"
						@update:model-value="(value: boolean) => (site[flag.key] = value ? 1 : 0)"
					/>
				</div>
			</SettingsSection>
			<p v-if="!settings.can_edit" class="text-ch-ink-3">Only an HR Manager, or a role that can change Payroll Settings, can change these settings.</p>
		</div>
		<div v-else class="flex justify-center py-8"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button v-if="settings?.can_edit" variant="solid" label="Save settings" :disabled="!valid" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>

	<StructureRulesDialog v-model:open="rulesOpen" :company="company" />
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog, FormControl, LoadingIndicator, MultiSelect, Switch, toast } from "frappe-ui"
import StatusBadge from "@/components/StatusBadge.vue"
import LinkField from "@/components/fields/LinkField.vue"
import { api } from "@/data/api"
import { clearPayrollCycles, cycleFor, cycleMonth } from "@/data/payroll"
import { getPayrollSettings, savePayrollSettings, type PayrollSettings, type SiteSettings } from "@/data/payrollDashboard"
import { addDays, formatDateShort, today } from "@/utils/format"
import SettingsSection from "./SettingsSection.vue"
import StructureRulesDialog from "./StructureRulesDialog.vue"

const FLAGS: { key: "include_holidays_in_total_working_days" | "process_payroll_accounting_entry_based_on_employee"; label: string; hint: string }[] = [
	{
		key: "include_holidays_in_total_working_days",
		label: "Count holidays as working days",
		hint: "Holidays are part of the days a salary is spread over. Without it, a day of unpaid leave costs more.",
	},
	{
		key: "process_payroll_accounting_entry_based_on_employee",
		label: "Book payroll per employee",
		hint: "The accrual journal names each employee on the payroll payable line. Without it, one line carries the whole run.",
	},
]

/** The company's own pay cycle and advance recovery, and the calculation rules of HRMS's Payroll
 * Settings, which every company of the site shares. */
const props = defineProps<{
	company: string
	/** The cycle the dashboard shows, previewed with the start day in the form. */
	from?: string
	to?: string
}>()
const emit = defineEmits<{ saved: [] }>()
const open = defineModel<boolean>("open", { default: false })

const settings = ref<PayrollSettings | null>(null)
const startDay = ref<number | string>(1)
const autoRecover = ref(false)
const site = ref({} as SiteSettings)
const submitterRoles = ref<string[]>([])
const costCenter = ref("")
const roleOptions = ref<{ label: string; value: string }[]>([])
const saving = ref(false)
const rulesOpen = ref(false)

watch(open, async (value) => {
	if (!value) return
	settings.value = null
	settings.value = await getPayrollSettings(props.company)
	startDay.value = settings.value.start_day
	autoRecover.value = !!settings.value.auto_recover_advances
	site.value = { ...settings.value.site }
	submitterRoles.value = [...settings.value.submitter_roles]
	costCenter.value = settings.value.cost_center || ""
	roleOptions.value = submitterRoles.value.map((role) => ({ label: role, value: role }))
})

/** All roles, on first opening the picker; the link search needs only the select permission on Role. */
let rolesLoaded = false
async function loadRoles() {
	if (rolesLoaded) return
	rolesLoaded = true
	const roles = await api<{ value: string }[]>("frappe.desk.search.search_link", { doctype: "Role", txt: "", page_length: 1000 }).catch(() => {
		rolesLoaded = false
		return []
	})
	if (roles.length) roleOptions.value = roles.map((r) => ({ label: r.value, value: r.value }))
}

const day = computed(() => Number(startDay.value))
const valid = computed(() => Number.isInteger(day.value) && day.value >= 1 && day.value <= 28)
/** The day before the next cycle starts; a cycle from day 1 ends with its month. */
const endDay = computed(() => (!valid.value ? "" : day.value === 1 ? "Last day of the month" : `${day.value - 1}`))
const recoveryComponent = computed(() =>
	settings.value?.recovery_component ? `Deducted as ${settings.value.recovery_component}.` : "Needs the IOU Recovery Salary Component in CentHr Settings."
)
const cycleExample = computed(() => {
	if (!valid.value) return "Choose a day from 1 to 28."
	if (day.value === 1) return "Calendar months: the July cycle runs from 1 July to 31 July."
	return `The July cycle runs from ${day.value} June to ${day.value - 1} July. A cycle is named after the month it ends in.`
})
/** The dashboard's cycle and the next one, for the start day in the form. The dashboard's cycle is the
 * one that ends in the same month, so the preview shows how a new start day moves it. */
const previews = computed(() => {
	if (!valid.value) return []
	const next = cycleFor(day.value, addDays(cycleFor(day.value, today()).to, 1))
	const rows = [{ label: "Next cycle", icon: "lucide-clock", ...next }]
	if (props.to) {
		const selected = cycleFor(day.value, `${props.to.slice(0, 8)}01`)
		rows.unshift({ label: `Selected cycle (${cycleMonth(selected.to)} ${selected.to.slice(0, 4)})`, icon: "lucide-calendar-check", ...selected })
	}
	return rows
})

/** HRMS's own Payroll Settings hold the calculation rules, and more of them than are shown here. */
function openDesk() {
	window.open("/desk/payroll-settings", "_blank")
}

async function save() {
	saving.value = true
	try {
		const rolesChanged = [...submitterRoles.value].sort().join("|") !== [...settings.value!.submitter_roles].sort().join("|")
		await savePayrollSettings(
			props.company,
			day.value,
			autoRecover.value,
			site.value,
			rolesChanged ? submitterRoles.value : undefined,
			costCenter.value || null
		)
		clearPayrollCycles(props.company)
		toast.success("Payroll settings saved")
		open.value = false
		emit("saved")
	} finally {
		saving.value = false
	}
}
</script>
