<template>
	<QuickViewShell :open="!!name" :loading="!slip" @close="$emit('close')">
		<template #header>
			<template v-if="slip">
				<span class="flex size-10 shrink-0 items-center justify-center rounded-4 bg-white/10 text-[14px] font-semibold" aria-hidden="true">{{ initials(slip.employee_name) }}</span>
				<div class="min-w-0">
					<div class="flex flex-wrap items-center gap-2">
						<h3 class="truncate text-[16px] font-semibold leading-5">{{ slip.employee_name }}</h3>
						<span class="rounded-full bg-white/10 px-2 py-0.5 text-[11.5px] font-medium tabular-nums">{{ slip.employee }}</span>
						<StatusBadge pill doctype="Salary Slip" :status="slip.status" />
					</div>
					<p class="mt-0.5 truncate text-[12.5px] text-white/60">{{ [slip.designation, slip.department, slip.name].filter(Boolean).join(" · ") }}</p>
				</div>
				<QuickViewFigures :items="figures" />
			</template>
			<h3 v-else class="text-[16px] font-semibold leading-5">Salary slip</h3>
		</template>

		<template v-if="slip">
			<SalarySlipBreakdown :slip="slip">
				<section v-if="comparison" class="rounded-5 border border-ch-line bg-ch-surface px-4 py-3">
					<header class="flex flex-wrap items-center gap-2">
						<span class="lucide-file-spreadsheet size-4 text-ch-ink-3" aria-hidden="true" />
						<h4 class="text-[12px] font-semibold uppercase tracking-wide text-ch-ink-2">Master Excel comparison</h4>
						<StatusBadge pill :tone="RECONCILE_TONES[comparison.status]" :status="comparison.status" />
						<Button class="ml-auto" size="sm" variant="ghost" icon-right="lucide-arrow-up-right" label="Open reconciliation" @click="$emit('reconcile')" />
					</header>
					<dl class="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
						<div v-for="item in compared" :key="item.label" class="min-w-0">
							<dt class="truncate text-[10.5px] font-medium uppercase tracking-wide text-ch-ink-3">{{ item.label }}</dt>
							<dd class="truncate font-semibold tabular-nums" :class="item.tone ? `text-ch-${item.tone}-ink` : 'text-ch-ink'">{{ item.value }}</dd>
						</div>
					</dl>
					<p v-if="comparison.remarks.length" class="mt-2 text-[12.5px] text-ch-ink-3">{{ comparison.remarks.join("; ") }}</p>
				</section>
			</SalarySlipBreakdown>

			<p v-if="slip.bank_name || slip.bank_account_no" class="text-ch-ink-3">
				Paid to {{ [slip.bank_name, slip.bank_account_no].filter(Boolean).join(" · ") }}
			</p>
		</template>

		<template v-if="slip" #footer>
			<div class="flex flex-wrap items-center gap-2">
				<template v-for="item in equation" :key="item.label">
					<span v-if="item.sign" class="text-[15px] text-ch-ink-3" aria-hidden="true">{{ item.sign }}</span>
					<div class="rounded-4 border px-3 py-1.5" :class="item.tone ? `border-transparent bg-ch-${item.tone}-bg text-ch-${item.tone}-ink` : 'border-ch-line text-ch-ink'">
						<div class="text-[10.5px] font-medium uppercase tracking-wide" :class="item.tone ? '' : 'text-ch-ink-3'">{{ item.label }}</div>
						<div class="text-[14px] font-semibold tabular-nums">{{ money(item.value) }}</div>
					</div>
				</template>
			</div>
			<div class="ml-auto flex flex-wrap gap-2">
				<Button v-if="editable" icon-left="lucide-refresh-cw" label="Recalculate" @click="$emit('action', 'recalculate', slip.name)" />
				<Button icon-left="lucide-file-text" label="View salary slip" :route="routeFor('Salary Slip', slip.name)!" />
				<Button v-if="editable" variant="solid" theme="red" icon-left="lucide-trash-2" label="Delete slip" @click="$emit('action', 'delete', slip.name)" />
			</div>
		</template>
	</QuickViewShell>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button } from "frappe-ui"
import QuickViewFigures from "@/components/QuickViewFigures.vue"
import QuickViewShell from "@/components/QuickViewShell.vue"
import SalarySlipBreakdown from "@/components/SalarySlipBreakdown.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { RECONCILE_TONES, type ReconcileRow } from "@/data/masterSheet"
import { getSlipDetails, type SlipDetails } from "@/data/payrollDashboard"
import { formatCurrency, formatNumber, initials } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import type { Tone } from "@/utils/status"

/** A salary slip at a glance, without leaving the dashboard: days, earnings, deductions and net pay,
 * and how it compares with the cycle's master Excel sheet. */
const props = defineProps<{
	name: string | null
	/** Without the actions that change a draft slip. */
	readonly?: boolean
	/** The slip's row in the Excel reconciliation, when the cycle has a master sheet. */
	comparison?: ReconcileRow | null
}>()
defineEmits<{ close: []; action: [action: "recalculate" | "delete", name: string]; reconcile: [] }>()

const slip = ref<SlipDetails | null>(null)
watch(
	() => props.name,
	async (name) => {
		slip.value = null
		if (name) slip.value = await getSlipDetails(name)
	},
	{ immediate: true }
)

const money = (value: number | null) => (value === null ? "—" : formatCurrency(value, slip.value?.currency))
const editable = computed(() => slip.value?.docstatus === 0 && !props.readonly)
const netTone = computed<Tone>(() => (slip.value!.net_pay > 0 ? "green" : "red"))

const figures = computed(() => [
	{ label: "Gross pay", value: money(slip.value!.gross_pay) },
	{ label: "Deductions", value: `−${money(slip.value!.total_deduction)}` },
	{ label: "Net pay", value: money(slip.value!.net_pay), tone: netTone.value },
])
const equation = computed<{ label: string; value: number; sign?: string; tone?: Tone }[]>(() => [
	{ label: "Gross pay", value: slip.value!.gross_pay },
	{ label: "Total deductions", value: slip.value!.total_deduction, sign: "−" },
	{ label: "Net payable", value: slip.value!.net_pay, sign: "=", tone: netTone.value },
])

const days = (value: number | null) => (value === null ? "—" : `${formatNumber(value)}d`)
const compared = computed<{ label: string; value: string; tone?: Tone }[]>(() => {
	const row = props.comparison!
	return [
		{ label: "ERP net pay", value: money(row.erp_net_pay) },
		{ label: "Excel net pay", value: money(row.excel_net_pay) },
		{ label: "Variance (net)", value: money(row.variance), tone: row.variance === null ? undefined : row.variance ? "red" : "green" },
		{ label: "Paid days (ERP vs Excel)", value: `${days(row.erp_payment_days)} vs ${days(row.excel_payment_days)}` },
	]
})
</script>
