<template>
	<div class="flex flex-col gap-3 text-[13px]">
		<SettingsSection title="Obligation" icon="lucide-shield">
			<template #aside>
				<Switch v-model="active" :label="active ? 'Active' : 'Disabled'" />
			</template>
			<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<FormControl v-model="record.obligation_name" label="Name" placeholder="For example: PAYE, Pension" required />
				<LinkField v-model="record.company" doctype="Company" label="Company" required size="md" :disabled="!!record.name" />
				<LinkField
					v-model="record.payment_account"
					doctype="Account"
					label="Usually paid from"
					size="md"
					:filters="paymentFilters"
					description="The bank or cash account a payment request suggests."
				/>
			</div>
		</SettingsSection>

		<SettingsSection title="Liability accounts" icon="lucide-landmark">
			<template #aside>
				<StatusBadge pill tone="blue" :status="`${filled} linked`" />
			</template>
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
				<span v-if="!index" class="w-20 shrink-0 rounded-full bg-ch-subtle px-2 py-0.5 text-center text-[12px] font-medium text-ch-ink-2">Primary</span>
				<Button v-else size="sm" icon="lucide-x" aria-label="Remove account" tooltip="Remove" class="w-20 shrink-0" @click="accounts.splice(index, 1)" />
			</div>
			<div class="flex flex-wrap items-center gap-3">
				<Button size="sm" icon-left="lucide-plus" label="Add account" :disabled="accounts.some((a) => !a)" @click="accounts.push('')" />
				<p class="min-w-0 flex-1 text-ch-ink-3">
					Plain liability accounts that payroll credits for this obligation, such as the employee and the employer pension accounts. A
					payment is booked to them up to what each holds.
				</p>
			</div>
		</SettingsSection>

		<SettingsSection title="When it falls due" icon="lucide-calendar-days">
			<template #aside>
				<StatusBadge pill :tone="record.frequency === NO_DEADLINE ? 'gray' : 'green'" :status="record.frequency" />
			</template>
			<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<FormControl v-model="record.frequency" type="select" label="Falls due" :options="FREQUENCIES" />
				<FormControl v-if="record.frequency === 'Monthly'" v-model="record.due_rule" type="select" label="Due rule" :options="DUE_RULES" />
				<FormControl
					v-if="workingDays"
					v-model="record.working_days"
					type="number"
					label="Working days after the cycle ends"
					:min="1"
					description="Weekends and the holidays of the company's default holiday list are not counted."
				/>
				<FormControl
					v-else-if="record.frequency !== NO_DEADLINE"
					v-model="record.due_day"
					type="number"
					label="Due on day of the month"
					:min="1"
					:max="31"
					description="31 means the last day of the month."
				/>
				<FormControl
					v-if="!['Monthly', NO_DEADLINE].includes(record.frequency)"
					v-model="record.due_months"
					label="Due months"
					placeholder="For example: 1, 4, 7, 10"
					description="Month numbers, separated by commas. Leave empty for the usual months of the frequency."
				/>
			</div>
			<p v-if="record.frequency === NO_DEADLINE" class="text-ch-ink-3">The obligation is tracked but is never overdue.</p>
		</SettingsSection>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { Button, FormControl, Switch } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SettingsSection from "../SettingsSection.vue"
import { DUE_RULES, FREQUENCIES, NO_DEADLINE, WORKING_DAYS } from "./obligationRules"

/** The form of one statutory obligation. `record` is edited in place; `accounts` holds its liability
 * accounts, the primary one first. */
const props = defineProps<{ record: Record<string, any> }>()
const accounts = defineModel<string[]>("accounts", { required: true })

const record = computed(() => props.record)
const filled = computed(() => accounts.value.filter(Boolean).length)
const workingDays = computed(() => record.value.frequency === "Monthly" && record.value.due_rule === WORKING_DAYS)
const active = computed({
	get: () => !record.value.disabled,
	set: (value: boolean) => (record.value.disabled = value ? 0 : 1),
})
const liabilityFilters = computed(() => ({
	company: record.value.company,
	is_group: 0,
	root_type: "Liability",
	account_type: ["not in", ["Payable", "Receivable"]],
}))
const paymentFilters = computed(() => ({ company: record.value.company, is_group: 0, account_type: ["in", ["Bank", "Cash"]] }))
</script>
