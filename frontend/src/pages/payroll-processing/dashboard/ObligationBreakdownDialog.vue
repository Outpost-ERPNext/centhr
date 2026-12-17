<template>
	<Dialog :open="!!obligation" :title="`${obligation?.obligation_name || ''}: employee breakdown`" size="4xl" @update:open="(value: boolean) => !value && $emit('close')">
		<div v-if="breakdown" class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Schedule period: <span class="font-medium text-ch-ink">{{ formatDate(breakdown.from_date) }} to {{ formatDate(breakdown.to_date) }}</span>
			</p>
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
				<StatCard compact label="From salary slips" :value="money(breakdown.total)" />
				<StatCard compact label="Booked without a slip" :value="money(breakdown.difference)" :tone="breakdown.difference ? 'amber' : undefined" />
				<StatCard compact label="Payable in the period" :value="money(breakdown.payable)" />
				<StatCard compact label="Contributing employees" :value="formatNumber(breakdown.employees)" />
				<StatCard compact label="Avg / employee" :value="money(breakdown.employees ? breakdown.total / breakdown.employees : 0)" />
			</div>
			<div v-if="breakdown.difference && breakdown.direct_entries.length" class="flex flex-wrap items-center gap-1.5">
				<span class="text-ch-ink-3">Booked without a slip by</span>
				<a
					v-for="entry in breakdown.direct_entries"
					:key="`${entry.voucher_type}-${entry.voucher_no}`"
					:href="voucherRoute(entry)"
					target="_blank"
					class="inline-flex items-center gap-1 rounded-full border border-ch-line bg-ch-subtle px-2 py-0.5 text-[12px] text-ch-ink-2 hover:text-ch-ink hover:underline"
					:title="`${entry.voucher_type} ${entry.voucher_no}, ${formatDate(entry.date)}`"
				>
					<span class="font-medium">{{ entry.voucher_no }}</span>
					<span class="tabular-nums">{{ money(entry.amount) }}</span>
				</a>
			</div>
			<div class="flex flex-wrap items-center gap-2">
				<p class="mr-auto min-w-0 flex-1 basis-64 text-ch-ink-3">
					<template v-if="breakdown.components.length">Salary components booked to the liability accounts: {{ breakdown.components.join(", ") }}.</template>
					<template v-else>No salary component is booked to this obligation's liability accounts, so nothing comes from salary slips.</template>
				</p>
				<div class="relative w-60">
					<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
					<input
						v-model="search"
						type="search"
						placeholder="Search by name, ID, department…"
						aria-label="Search employees"
						class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
					/>
				</div>
				<Button icon-left="lucide-file-spreadsheet" label="Export (Excel)" :disabled="!breakdown.rows.length" :loading="exporting" @click="exportRows" />
			</div>
			<div class="max-h-[50vh] overflow-auto rounded-4 border border-ch-line">
				<table class="w-full min-w-[640px] text-left">
					<thead class="sticky top-0 z-[1] bg-ch-subtle text-ch-ink-3">
						<tr>
							<th class="px-3 py-2 font-normal">Employee</th>
							<th class="px-3 py-2 font-normal">Department</th>
							<th class="px-3 py-2 font-normal">Salary slip</th>
							<th v-for="component in breakdown.components" :key="component" class="px-3 py-2 text-right font-normal">{{ component }}</th>
							<th class="px-3 py-2 text-right font-normal">Total</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="row in shownRows" :key="row.employee" class="border-t border-ch-line">
							<td class="px-3 py-1.5">
								<div class="font-medium text-ch-ink">{{ row.employee_name }}</div>
								<div class="text-[12px] text-ch-ink-3">{{ [row.employee, row.designation].filter(Boolean).join(" · ") }}</div>
							</td>
							<td class="px-3 py-1.5">
								<div class="text-ch-ink-2">{{ row.department || "—" }}</div>
								<span v-if="row.salary_slips.length > 1" class="rounded-full bg-ch-green-bg px-2 py-0.5 text-[11px] font-medium text-ch-green-ink">
									{{ row.salary_slips.length }} payroll runs
								</span>
							</td>
							<td class="px-3 py-1.5">
								<div class="flex flex-col">
									<button v-for="slip in row.salary_slips" :key="slip" type="button" class="flex items-center gap-1 text-left text-ch-primary hover:underline" title="View the salary slip" @click="slipShown = slip">
										{{ slip }} <span class="lucide-eye size-3 shrink-0" aria-hidden="true" />
									</button>
								</div>
							</td>
							<td v-for="component in breakdown.components" :key="component" class="px-3 py-1.5 text-right tabular-nums">{{ money(row.components[component] || 0) }}</td>
							<td class="px-3 py-1.5 text-right font-medium tabular-nums">{{ money(row.amount) }}</td>
						</tr>
						<tr v-if="!shownRows.length">
							<td :colspan="breakdown.components.length + 4" class="px-3 py-6 text-center text-ch-ink-3">
								{{ breakdown.rows.length ? "No employee matches the search" : "No submitted salary slip of this cycle carries these components" }}
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<p class="text-ch-ink-3">Showing {{ shownRows.length }} of {{ breakdown.rows.length }} employees</p>
		</div>
		<div v-else class="flex justify-center py-10"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
	</Dialog>
	<SalarySlipQuickView :name="slipShown" readonly @close="slipShown = null" />
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog, LoadingIndicator } from "frappe-ui"
import StatCard from "@/components/StatCard.vue"
import { exportObligationBreakdown, getObligationBreakdown, type Obligation, type ObligationBreakdown, type Scope, type Voucher } from "@/data/payrollDashboard"
import { formatCurrency, formatDate, formatNumber } from "@/utils/format"
import SalarySlipQuickView from "../SalarySlipQuickView.vue"

/** Who an obligation's liability of the cycle comes from, by the salary components booked to its account. */
const props = defineProps<{ scope: Scope; obligation: Obligation | null }>()
defineEmits<{ close: [] }>()

const breakdown = ref<ObligationBreakdown | null>(null)
const exporting = ref(false)
const search = ref("")
const slipShown = ref<string | null>(null)
const shownRows = computed(() => {
	const term = search.value.trim().toLowerCase()
	const rows = breakdown.value?.rows || []
	return term ? rows.filter((r) => [r.employee, r.employee_name, r.department, r.designation].some((v) => v?.toLowerCase().includes(term))) : rows
})
watch(
	() => props.obligation,
	async (obligation) => {
		breakdown.value = null
		search.value = ""
		if (obligation) breakdown.value = await getObligationBreakdown(obligation.name, props.scope)
	},
	{ immediate: true }
)

const money = (value: number) => formatCurrency(value, props.obligation?.currency || breakdown.value?.rows[0]?.currency)
/** Desk opens a voucher by the slug of its DocType. */
const voucherRoute = (voucher: Voucher) => `/desk/${voucher.voucher_type.toLowerCase().replace(/ /g, "-")}/${encodeURIComponent(voucher.voucher_no)}`

async function exportRows() {
	exporting.value = true
	try {
		await exportObligationBreakdown(props.obligation!.name, props.scope)
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}
</script>
