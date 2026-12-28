<template>
	<section class="flex flex-col gap-3 rounded-5 border border-ch-line bg-ch-surface px-4 py-3 text-[13px]">
		<div class="flex flex-wrap items-center gap-x-3 gap-y-2">
			<span class="lucide-banknote size-4 text-ch-ink-3" />
			<RouterLink :to="routeFor('Payroll Entry', run.name)!" class="font-medium text-ch-ink hover:underline">{{ run.name }}</RouterLink>
			<StatusBadge pill doctype="Payroll Entry" :status="run.status" />
			<StatusBadge v-if="run.batch === 'Exited'" pill tone="red" status="Exited employees" />
			<StatusBadge v-else-if="run.batch !== 'Regular'" pill tone="blue" :status="`${run.batch} batch`" />
			<StatusBadge v-if="request" pill :tone="REQUEST_TONES[request.status]" :status="`Payment ${request.status.toLowerCase()}`" />
			<span class="text-ch-ink-3">{{ formatNumber(run.number_of_employees) }} employees</span>
			<!-- What the run made: its salary slips, shown in the list below, and its journal entries -->
			<button
				v-if="run.slip_counts.total"
				type="button"
				class="flex items-center gap-1 rounded-full bg-ch-subtle px-2.5 py-0.5 text-[12px] font-medium text-ch-ink-2 hover:text-ch-ink"
				:title="`Show the salary slips of ${run.name} below`"
				@click="emit('show-slips', run.name)"
			>
				<span class="lucide-receipt size-3.5" />
				{{ formatNumber(run.slip_counts.total) }} slips<template v-if="run.slip_counts.draft"> · {{ formatNumber(run.slip_counts.draft) }} draft</template>
			</button>
			<Dropdown v-if="journals.length" :options="journals">
				<button type="button" class="flex items-center gap-1 rounded-full bg-ch-subtle px-2.5 py-0.5 text-[12px] font-medium text-ch-ink-2 hover:text-ch-ink">
					<span class="lucide-book-open size-3.5" />
					{{ journals.length }} {{ journals.length === 1 ? "JV" : "JVs" }}
					<span class="lucide-chevron-down size-3" />
				</button>
			</Dropdown>

			<div class="ml-auto flex items-center gap-1.5">
				<Button
					v-if="canCreateMissing"
					:icon-left="STEPS.create_slips.icon"
					:label="`Create ${formatNumber(run.missing_slips)} missing ${run.missing_slips === 1 ? 'slip' : 'slips'}`"
					:disabled="busy"
					@click="start('create_slips')"
				/>
				<Button
					v-if="run.next_step"
					variant="solid"
					:icon-left="STEPS[run.next_step].icon"
					:label="STEPS[run.next_step].label"
					:loading="busy"
					:disabled="stepBlocked"
					:tooltip="stepBlocked ? 'You may not submit salary slips' : undefined"
					@click="start(run.next_step)"
				/>
				<Button
					v-if="run.has_withheld_salaries && run.payouts.length"
					:icon-left="STEPS.release_withheld.icon"
					:label="STEPS.release_withheld.label"
					:disabled="busy"
					@click="start('release_withheld')"
				/>
				<Button v-if="run.salary_slips_created" icon-left="lucide-landmark" label="Payout list" @click="payoutsOpen = true" />
				<Dropdown v-if="run.docstatus === 1 && can('Payroll Entry').cancel" :options="moreOptions" align="end">
					<Button icon="lucide-ellipsis" aria-label="More payroll actions" :disabled="busy" />
				</Dropdown>
			</div>
		</div>

		<ol class="flex flex-wrap gap-x-5 gap-y-1">
			<li v-for="stage in stages(run)" :key="stage.label" class="flex items-center gap-1.5" :class="stage.done ? 'text-ch-ink' : 'text-ch-ink-3'">
				<span class="size-4" :class="stage.done ? 'lucide-circle-check text-ch-green-ink' : 'lucide-circle-dashed'" />
				{{ stage.label }}
			</li>
		</ol>

		<p v-if="run.unbooked_slips" class="text-ch-amber-ink">
			{{ formatNumber(run.unbooked_slips) }} submitted {{ run.unbooked_slips === 1 ? "slip has" : "slips have" }} no accrual journal entry yet.
			Book the accrual before the payment is requested.
		</p>
		<p v-if="run.status === 'Queued'" class="flex items-center gap-2 text-ch-amber-ink">
			<LoadingIndicator class="size-3.5" /> Working in the background. This updates by itself.
		</p>
		<p v-else-if="run.status === 'Failed' && run.error_message" class="rounded-4 bg-ch-red-bg px-3 py-2 text-ch-red-ink">
			{{ stripHtml(run.error_message) }}
		</p>
		<p v-else-if="request?.status === 'Requested'" class="text-ch-ink-3">Payment requested. The salaries are paid from the Payment Dashboard.</p>
		<p v-else-if="request?.status === 'Pending Approval' && !request.can_decide" class="text-ch-amber-ink">
			Waiting for Accounts to approve the payment request. The bank entry is made after that.
		</p>
		<PaymentRequestLine v-if="request" :request="request" @changed="emit('changed', run)" />
		<p v-if="run.payouts.length" class="flex flex-wrap items-center gap-2 text-ch-ink-3">
			Payment (bank entries):
			<a v-for="je in run.payouts" :key="je.name" :href="`/desk/journal-entry/${encodeURIComponent(je.name)}`" target="_blank" class="text-ch-ink hover:underline">
				{{ je.name }} ({{ je.docstatus ? "Submitted" : "Draft" }})
			</a>
		</p>
	</section>

	<Dialog v-model:open="accountOpen" :title="pending ? STEPS[pending].label : ''">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">{{ pending && STEPS[pending].confirm }}</p>
			<LinkField v-model="account" doctype="Account" label="Pay from" required size="md" :filters="accountFilters" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="accountOpen = false" />
				<Button variant="solid" label="Continue" :disabled="!account" :loading="busy" @click="runStep(pending!)" />
			</div>
		</template>
	</Dialog>

	<PayoutListDialog :payroll-entry="payoutsOpen ? run.name : null" @close="payoutsOpen = false" />
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import { Button, Dialog, Dropdown, LoadingIndicator, dialog, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { stripHtml } from "@/data/api"
import { can } from "@/data/permissions"
import { REQUEST_TONES } from "@/data/payrollDashboard"
import { STEPS, runPayrollStep, stages, type PayrollRun, type StepKey } from "@/data/payrollRun"
import { formatNumber } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import PaymentRequestLine from "./PaymentRequestLine.vue"
import PayoutListDialog from "./PayoutListDialog.vue"

const props = defineProps<{
	run: PayrollRun
	/** False when the user may not submit salary slips; the Submit step is then disabled. */
	canSubmitSlips?: boolean
}>()
const emit = defineEmits<{ changed: [run: PayrollRun]; "show-slips": [payrollEntry: string] }>()

const busy = ref(false)
const request = computed(() => props.run.payment_request)
const payoutsOpen = ref(false)
const pending = ref<StepKey | null>(null)
const accountOpen = ref(false)
const account = ref<string | null>(null)

// As in the HRMS Payroll Entry form: pay out of a bank or cash ledger of the company
const accountFilters = computed(() => ({ company: props.run.company, is_group: 0, account_type: ["in", ["Bank", "Cash"]] }))
// Accruals book the salaries; payments are the bank or cash entries that paid them
const journals = computed(() =>
	[
		...props.run.accruals.map((je) => ({ ...je, kind: je.title === "Employer Contribution" ? "Employer contribution" : "Accrual" })),
		...props.run.payouts.map((je) => ({ ...je, kind: "Payment" })),
	].map((je) => ({
		label: `${je.name} · ${je.kind}${je.docstatus ? "" : " (draft)"}`,
		icon: "lucide-external-link",
		onClick: () => window.open(`/desk/journal-entry/${encodeURIComponent(je.name)}`, "_blank"),
	}))
)
// Employees of the run lost their slip, after a partial failure or a deleted draft
const canCreateMissing = computed(
	() =>
		props.run.docstatus === 1 &&
		props.run.status !== "Queued" &&
		!!props.run.salary_slips_created &&
		!props.run.salary_slips_submitted &&
		props.run.missing_slips > 0 &&
		props.run.next_step !== "create_slips"
)
const stepBlocked = computed(() => props.run.next_step === "submit_slips" && props.canSubmitSlips === false)
const moreOptions = computed(() => [{ label: STEPS.cancel.label, icon: STEPS.cancel.icon, onClick: () => start("cancel") }])

function start(step: StepKey) {
	pending.value = step
	if (STEPS[step].needsAccount) {
		account.value = props.run.payment_account
		accountOpen.value = true
		return
	}
	dialog.confirm({
		title: STEPS[step].label,
		message: STEPS[step].confirm,
		confirmLabel: STEPS[step].danger ? "Cancel payroll" : "Continue",
		theme: STEPS[step].danger ? "red" : undefined,
		onConfirm: () => runStep(step),
	})
}

async function runStep(step: StepKey) {
	busy.value = true
	try {
		const run = await runPayrollStep(props.run.name, step, STEPS[step].needsAccount ? account.value : null)
		accountOpen.value = false
		toast.success(run.status === "Queued" ? "Started in the background" : `${STEPS[step].label}: done`)
		emit("changed", run)
	} finally {
		busy.value = false
	}
}
</script>
