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
									<div class="text-ch-ink">{{ row.liability_account }}</div>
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
				<p class="text-[12.5px] text-ch-ink-3">Credits to the liability account are what payroll accrued. Debits are the statutory payments.</p>
			</template>

			<div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<FormControl v-model="editing.obligation_name" label="Obligation" placeholder="For example: PAYE, Pension" required />
				<LinkField v-model="editing.company" doctype="Company" label="Company" required size="md" :disabled="!!editing.name" />
				<LinkField v-model="editing.liability_account" doctype="Account" label="Liability account" required size="md" :filters="liabilityFilters" />
				<LinkField v-model="editing.payment_account" doctype="Account" label="Usually paid from" size="md" :filters="paymentFilters" />
				<FormControl v-model="editing.frequency" type="select" label="Falls due" :options="FREQUENCIES" />
				<FormControl v-model="editing.due_day" type="number" label="Due on day of the month" :min="1" :max="31" />
				<FormControl
					v-if="editing.frequency !== 'Monthly'"
					v-model="editing.due_months"
					label="Due months"
					placeholder="For example: 1, 4, 7, 10"
					description="Month numbers, separated by commas. Leave empty for the usual months of the frequency."
				/>
				<label class="flex items-center gap-2 self-end pb-1 text-ch-ink-2"><Checkbox v-model="disabled" /> Disabled</label>
				<p class="text-ch-ink-3 sm:col-span-2">
					The liability account is the plain liability account that payroll credits for this obligation, not a payable party account.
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
import { computed, watch } from "vue"
import { Button, Checkbox, Dialog, FormControl, dialog, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { useRecords } from "@/data/records"
import type { Tone } from "@/utils/status"

const FREQUENCIES = ["Monthly", "Quarterly", "Bi-Annually", "Yearly"]
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const QUARTER_MONTHS = [1, 4, 7, 10]
const RULE_TONES: Record<string, Tone> = { Monthly: "green", Quarterly: "blue", "Bi-Annually": "blue", Yearly: "amber" }

/** Set up the statutory obligations of the company without leaving the dashboard. What a user may do
 * here follows their rights on Statutory Obligation. */
const props = defineProps<{ company: string }>()
const emit = defineEmits<{ changed: [] }>()
const open = defineModel<boolean>("open", { default: false })

const { rows, loading, saving, editing, rights, load, add, edit, save, remove } = useRecords<Record<string, any>>(
	"Statutory Obligation",
	["obligation_name", "company", "liability_account", "payment_account", "frequency", "due_day", "due_months", "disabled"],
	() => ({ frequency: "Monthly", due_day: 10, disabled: 0 })
)
const reload = () => load(props.company ? [["company", "=", props.company]] : [])
watch(open, (value) => {
	if (!value) return
	editing.value = null
	reload()
})

const heading = computed(() => (!editing.value ? "Statutory obligations" : editing.value.name ? `Edit ${editing.value.obligation_name}` : "Add obligation"))

/** "Monthly · day 10", "Bi-Annually · Mar & Dec · day 31" or "Annually · Mar · day 31". */
function deadlineRule(row: Record<string, any>) {
	const day = `day ${row.due_day}`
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
const complete = computed(() => !!(editing.value?.obligation_name && editing.value.company && editing.value.liability_account && editing.value.due_day))
const disabled = computed({
	get: () => !!editing.value?.disabled,
	set: (value: boolean) => (editing.value!.disabled = value ? 1 : 0),
})

async function saveAndReload() {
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
