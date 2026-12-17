<template>
	<Dialog v-model:open="open" size="4xl">
		<template #title>
			<div class="flex flex-wrap items-center gap-2.5 pr-2">
				<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-ch-subtle text-ch-ink-2" aria-hidden="true">
					<span class="lucide-shield size-4" />
				</span>
				<h3 class="text-[16px] font-semibold leading-5 text-ch-ink">{{ heading }}</h3>
				<template v-if="!editing">
					<span class="rounded-full bg-ch-green-bg px-2 py-0.5 text-[11.5px] font-medium text-ch-green-ink">{{ rows.length }} configured</span>
					<div class="ml-auto flex items-center gap-2">
						<Button v-if="rights.create" variant="solid" size="sm" icon-left="lucide-plus" label="Add obligation" @click="add({ company: company || undefined })" />
						<Button size="sm" icon-left="lucide-external-link" label="Desk" tooltip="Open the list of statutory obligations in Desk" @click="openDesk" />
					</div>
				</template>
			</div>
		</template>

		<div class="flex flex-col gap-3 text-[13px]">
			<template v-if="!editing">
				<div class="max-h-[56vh] overflow-auto rounded-4 border border-ch-line">
					<table class="w-full min-w-[720px] text-left">
						<thead class="sticky top-0 z-[1] bg-ch-subtle text-ch-ink-3">
							<tr>
								<th class="px-3 py-2 font-normal">Obligation</th>
								<th v-if="!company" class="px-3 py-2 font-normal">Company</th>
								<th class="px-3 py-2 font-normal">Deadline rule</th>
								<th class="px-3 py-2 font-normal">Linked accounts</th>
								<th class="px-3 py-2 font-normal">Status</th>
								<th class="w-28 px-3 py-2" />
							</tr>
						</thead>
						<tbody>
							<tr v-for="row in rows" :key="row.name" class="border-t border-ch-line">
								<td class="px-3 py-2 font-medium text-ch-ink">{{ row.obligation_name }}</td>
								<td v-if="!company" class="px-3 py-2 text-ch-ink-2">{{ row.company }}</td>
								<td class="px-3 py-2">
									<span
										class="inline-flex h-[22px] items-center gap-1.5 whitespace-nowrap rounded-full px-2 text-[12px] font-medium"
										:class="ruleClass(row)"
									>
										<span class="lucide-calendar-days size-3" aria-hidden="true" />
										{{ deadlineRule(row) }}
									</span>
								</td>
								<td class="px-3 py-2">
									<div v-for="account in row.accounts || [row.liability_account]" :key="account" class="text-ch-ink">{{ account }}</div>
									<div v-if="row.payment_account" class="text-[12px] text-ch-ink-3">Paid from {{ row.payment_account }}</div>
								</td>
								<td class="px-3 py-2"><StatusBadge pill :tone="row.disabled ? 'gray' : 'green'" :status="row.disabled ? 'Disabled' : 'Active'" /></td>
								<td class="px-3 py-2">
									<div class="flex justify-end gap-1">
										<Button v-if="rights.write" size="sm" icon-left="lucide-pencil" label="Edit" @click="edit(row)" />
										<Button v-if="rights.delete" size="sm" theme="red" icon="lucide-trash-2" aria-label="Delete" tooltip="Delete" @click="confirmRemove(row)" />
									</div>
								</td>
							</tr>
							<tr v-if="!rows.length">
								<td :colspan="company ? 5 : 6" class="px-3 py-8 text-center text-ch-ink-3">
									{{ loading ? "Loading…" : "No obligations set up yet. Add one for each statutory payment, such as tax or pension." }}
								</td>
							</tr>
						</tbody>
					</table>
				</div>
				<p class="text-[12.5px] text-ch-ink-3">Credits to the liability accounts are what payroll accrued. Debits are the statutory payments.</p>
			</template>

			<div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<FormControl v-model="editing.obligation_name" label="Obligation" placeholder="For example: PAYE, Pension" required />
				<LinkField v-model="editing.company" doctype="Company" label="Company" required size="md" :disabled="!!editing.name" />
				<LinkField v-model="editing.payment_account" doctype="Account" label="Usually paid from" size="md" :filters="paymentFilters" />
				<div class="flex flex-col gap-1.5 sm:col-span-2">
					<span class="text-[12px] text-ch-ink-2">Liability accounts <span class="text-ch-red-ink">*</span></span>
					<div v-for="(account, index) in accounts" :key="index" class="flex items-center gap-2">
						<div class="min-w-0 flex-1">
							<LinkField
								:model-value="account"
								doctype="Account"
								size="md"
								:placeholder="index ? 'Another liability account' : 'Liability account'"
								:filters="liabilityFilters"
								@update:model-value="(value) => (accounts[index] = value || '')"
							/>
						</div>
						<span v-if="!index" class="w-16 text-[12px] text-ch-ink-3">Primary</span>
						<Button v-else size="sm" icon="lucide-x" aria-label="Remove account" tooltip="Remove" class="w-16" @click="accounts.splice(index, 1)" />
					</div>
					<div>
						<Button size="sm" icon-left="lucide-plus" label="Add account" :disabled="accounts.some((a) => !a)" @click="accounts.push('')" />
					</div>
				</div>
				<FormControl v-model="editing.frequency" type="select" label="Falls due" :options="FREQUENCIES" />
				<FormControl v-if="editing.frequency === 'Monthly'" v-model="editing.due_rule" type="select" label="Due rule" :options="DUE_RULES" />
				<FormControl
					v-if="workingDays"
					v-model="editing.working_days"
					type="number"
					label="Working days after the cycle ends"
					:min="1"
					description="Weekends and the holidays of the company's default holiday list are not counted."
				/>
				<FormControl v-else-if="editing.frequency !== NO_DEADLINE" v-model="editing.due_day" type="number" label="Due on day of the month" :min="1" :max="31" description="31 means the last day of the month." />
				<FormControl
					v-if="!['Monthly', NO_DEADLINE].includes(editing.frequency)"
					v-model="editing.due_months"
					label="Due months"
					placeholder="For example: 1, 4, 7, 10"
					description="Month numbers, separated by commas. Leave empty for the usual months of the frequency. For quarter ends, enter 3, 6, 9, 12 with day 31."
				/>
				<p v-if="editing.frequency === NO_DEADLINE" class="self-center text-ch-ink-3">The obligation is tracked but is never overdue.</p>
				<label class="flex items-center gap-2 self-end pb-1 text-ch-ink-2"><Checkbox v-model="disabled" /> Disabled</label>
				<p class="text-ch-ink-3 sm:col-span-2">
					The liability accounts are the plain liability accounts that payroll credits for this obligation, not payable party accounts. For example, the
					employee and the employer pension accounts. A payment is booked to them up to what each holds.
				</p>
			</div>
		</div>

		<template v-if="editing" #actions>
			<div class="flex justify-end gap-2">
				<Button label="Back" @click="editing = null" />
				<Button variant="solid" label="Save" :disabled="!complete" :loading="saving" @click="saveAndReload" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Checkbox, Dialog, FormControl, dialog, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { getList } from "@/data/list"
import { useRecords } from "@/data/records"
import type { Tone } from "@/utils/status"

const NO_DEADLINE = "No deadline"
const WORKING_DAYS = "Working days after cycle end"
const FREQUENCIES = ["Monthly", "Quarterly", "Bi-Annually", "Yearly", NO_DEADLINE]
const DUE_RULES = [
	{ label: "Day of the next month", value: "Day of month" },
	{ label: "Working days after the cycle ends", value: WORKING_DAYS },
]
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const QUARTER_MONTHS = [1, 4, 7, 10]
const RULE_TONES: Record<string, Tone> = { Monthly: "green", Quarterly: "blue", "Bi-Annually": "blue", Yearly: "amber", [NO_DEADLINE]: "gray" }

/** Set up the statutory obligations of the company without leaving the dashboard. What a user may do
 * here follows their rights on Statutory Obligation. */
const props = defineProps<{ company: string; /** Opens the form in place of the list: on this obligation by its `name`, or on a new one with these values. */ record?: Record<string, any> | null }>()
const emit = defineEmits<{ changed: [] }>()
const open = defineModel<boolean>("open", { default: false })

const { rows, loading, saving, editing, rights, load, add, edit, save, remove } = useRecords<Record<string, any>>(
	"Statutory Obligation",
	["obligation_name", "company", "liability_account", "payment_account", "frequency", "due_rule", "working_days", "due_day", "due_months", "disabled"],
	() => ({ frequency: "Monthly", due_rule: "Day of month", working_days: 7, due_day: 10, disabled: 0 })
)
async function reload() {
	await load(props.company ? [["company", "=", props.company]] : [])
	// Each obligation's liability accounts, the primary one first
	const names = rows.value.map((row) => row.name)
	if (!names.length) return
	const lines = await getList<{ name: string; account: string; idx: number }>({
		doctype: "Statutory Obligation",
		fields: ["name", "accounts.account as account", "accounts.idx as idx"],
		filters: [["name", "in", names]],
		limit: 0,
	})
	const byObligation: Record<string, string[]> = {}
	lines.sort((x, y) => (x.idx || 0) - (y.idx || 0)).forEach((line) => line.account && (byObligation[line.name] ||= []).push(line.account))
	rows.value.forEach((row) => (row.accounts = byObligation[row.name] || [row.liability_account].filter(Boolean)))
}

// The accounts of the obligation in the form; the first is the primary one
const accounts = ref<string[]>([""])
watch(editing, (record) => {
	if (record) accounts.value = record.accounts?.length ? [...record.accounts] : [record.liability_account || ""]
})
const workingDays = computed(() => editing.value?.frequency === "Monthly" && editing.value?.due_rule === WORKING_DAYS)
watch(open, async (value) => {
	if (!value) return
	editing.value = null
	const { record } = props
	if (record && !record.name) add({ ...record })
	await reload()
	const saved = record?.name && rows.value.find((row) => row.name === record.name)
	if (saved && rights.value.write) edit(saved)
})

const heading = computed(() => (!editing.value ? "Statutory obligations" : editing.value.name ? `Edit ${editing.value.obligation_name}` : "Add obligation"))

/** "Monthly · day 10", "Monthly · 7 working days after the cycle", "Bi-Annually · Jul & Dec · last day" or "No deadline". */
function deadlineRule(row: Record<string, any>) {
	if (row.frequency === NO_DEADLINE) return NO_DEADLINE
	if (row.frequency === "Monthly" && row.due_rule === WORKING_DAYS) return `Monthly · ${row.working_days} working days after the cycle`
	const day = row.due_day >= 31 ? "last day" : `day ${row.due_day}`
	if (row.frequency === "Monthly") return `Monthly · ${day}`
	const set = String(row.due_months || "")
		.split(",")
		.map((month) => Number(month.trim()))
		.filter((month) => month >= 1 && month <= 12)
	// A quarterly obligation without months of its own falls due in the usual quarter months
	const months = (set.length ? set : row.frequency === "Quarterly" ? QUARTER_MONTHS : []).map((month) => MONTHS[month - 1])
	const frequency = row.frequency === "Yearly" ? "Annually" : row.frequency
	return [frequency, months.join(months.length === 2 ? " & " : ", "), day].filter(Boolean).join(" · ")
}

function ruleClass(row: Record<string, any>) {
	const tone = RULE_TONES[row.frequency] || "gray"
	return `bg-ch-${tone}-bg text-ch-${tone}-ink`
}

function openDesk() {
	window.open("/desk/statutory-obligation", "_blank")
}

const liabilityFilters = computed(() => ({ company: editing.value?.company, is_group: 0, root_type: "Liability", account_type: ["not in", ["Payable", "Receivable"]] }))
const paymentFilters = computed(() => ({ company: editing.value?.company, is_group: 0, account_type: ["in", ["Bank", "Cash"]] }))
const complete = computed(() => {
	const record = editing.value
	if (!record?.obligation_name || !record.company || !accounts.value.some(Boolean)) return false
	if (record.frequency === NO_DEADLINE) return true
	return workingDays.value ? Number(record.working_days) > 0 : !!record.due_day
})
const disabled = computed({
	get: () => !!editing.value?.disabled,
	set: (value: boolean) => (editing.value!.disabled = value ? 1 : 0),
})

async function saveAndReload() {
	const chosen = [...new Set(accounts.value.filter(Boolean))]
	Object.assign(editing.value!, { accounts: chosen.map((account) => ({ account })), liability_account: chosen[0] })
	await save()
	toast.success("Obligation saved")
	emit("changed")
	await reload()
}

function confirmRemove(row: Record<string, any>) {
	dialog.confirm({
		title: "Delete obligation",
		message: `Delete ${row.obligation_name}? Its ledger entries stay as they are; the Compliance tab only stops tracking it.`,
		confirmLabel: "Delete",
		theme: "red",
		onConfirm: async () => {
			await remove(row)
			emit("changed")
			await reload()
		},
	})
}
</script>
