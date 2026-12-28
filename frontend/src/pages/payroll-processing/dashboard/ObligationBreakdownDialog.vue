<template>
	<Dialog :open="!!obligation" size="7xl" @update:open="(value: boolean) => !value && $emit('close')">
		<template #title>
			<div class="pr-2">
				<div class="flex flex-wrap items-center gap-2">
					<h3 class="text-[16px] font-semibold leading-5 text-ch-ink">Employee breakdown — {{ obligation?.obligation_name }}</h3>
					<span v-if="breakdown" class="rounded-full bg-ch-green-bg px-2 py-0.5 text-[11.5px] font-medium text-ch-green-ink">
						{{ formatNumber(breakdown.employees) }} contributing {{ breakdown.employees === 1 ? "employee" : "employees" }}
					</span>
				</div>
				<p v-if="breakdown" class="mt-1 text-[12.5px] font-normal text-ch-ink-3">
					Schedule period: <span class="font-medium text-ch-ink">{{ formatDate(breakdown.from_date) }} to {{ formatDate(breakdown.to_date) }}</span>
				</p>
			</div>
		</template>
		<div v-if="breakdown" class="flex flex-col gap-3 text-[13px]">
			<div class="flex flex-wrap items-center gap-3">
				<div class="grid flex-1 basis-[min(100%,560px)] grid-cols-2 gap-2" :class="breakdown.difference ? 'sm:grid-cols-5' : 'sm:grid-cols-4'">
					<StatCard compact label="Total obligation" :value="money(breakdown.payable)" />
					<StatCard compact label="From salary slips" :value="money(breakdown.total)" tone="green" />
					<StatCard v-if="breakdown.difference" compact label="Booked without a slip" :value="money(breakdown.difference)" tone="amber" />
					<StatCard compact label="Employees" :value="formatNumber(breakdown.employees)" />
					<StatCard compact label="Avg / employee" :value="money(breakdown.employees ? breakdown.total / breakdown.employees : 0)" />
				</div>
				<div class="flex flex-wrap items-center gap-2">
					<div class="relative w-64">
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
			<p v-if="!breakdown.components.length" class="text-ch-ink-3">
				No salary component is booked to this obligation's liability accounts, so nothing comes from salary slips.
			</p>
			<div class="max-h-[50vh] overflow-auto rounded-4 border border-ch-line">
				<table class="w-full min-w-[1040px] text-left">
					<thead class="sticky top-0 z-[1] bg-ch-subtle text-ch-ink-3">
						<tr>
							<th class="w-10 px-3 py-2 font-normal">#</th>
							<th class="px-3 py-2 font-normal">Emp ID</th>
							<th class="px-3 py-2 font-normal">Employee &amp; designation</th>
							<th class="px-3 py-2 font-normal">Department</th>
							<th class="px-3 py-2 font-normal">Component breakdown</th>
							<th class="px-3 py-2 text-right font-normal">Total amount</th>
							<th class="px-3 py-2 text-right font-normal">Salary slip</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="(row, index) in shownRows" :key="row.employee" class="border-t border-ch-line">
							<td class="px-3 py-2 tabular-nums text-ch-ink-3">{{ index + 1 }}</td>
							<td class="px-3 py-2">
								<span class="whitespace-nowrap rounded-3 border border-ch-line px-2 py-1 text-[12px] font-medium tabular-nums text-ch-ink">{{ row.employee }}</span>
							</td>
							<td class="px-3 py-2">
								<div class="font-medium text-ch-ink">{{ row.employee_name }}</div>
								<div v-if="row.designation" class="text-[12px] text-ch-ink-3">{{ row.designation }}</div>
							</td>
							<td class="px-3 py-2">
								<div class="text-ch-ink-2">{{ row.department || "—" }}</div>
								<span v-if="row.salary_slips.length > 1" class="mt-0.5 inline-block rounded-full bg-ch-green-bg px-2 py-0.5 text-[11px] font-medium text-ch-green-ink">
									{{ row.salary_slips.length }} payroll runs
								</span>
							</td>
							<td class="px-3 py-2">
								<div class="flex w-80 flex-col gap-1">
									<div v-for="[component, amount] in bookedComponents(row)" :key="component" class="flex items-center justify-between gap-3 rounded-3 border border-ch-line px-2 py-0.5">
										<span class="min-w-0 truncate text-[12px] text-ch-ink-3" :title="component">{{ component }}</span>
										<span class="shrink-0 font-medium tabular-nums text-ch-ink">{{ money(amount) }}</span>
									</div>
								</div>
							</td>
							<td class="whitespace-nowrap px-3 py-2 text-right font-semibold tabular-nums text-ch-green-ink">{{ money(row.amount) }}</td>
							<td class="px-3 py-2">
								<div class="flex flex-col items-end gap-1">
									<Button
										v-for="(slip, slipIndex) in row.salary_slips"
										:key="slip"
										variant="outline"
										icon-left="lucide-eye"
										:label="row.salary_slips.length > 1 ? `View slip ${slipIndex + 1}` : 'View slip'"
										:title="slip"
										@click="slipShown = slip"
									/>
								</div>
							</td>
						</tr>
						<tr v-if="!shownRows.length">
							<td colspan="7" class="px-3 py-6 text-center text-ch-ink-3">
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
import { exportObligationBreakdown, getObligationBreakdown, type Obligation, type ObligationBreakdown, type Scope, voucherRoute } from "@/data/payrollDashboard"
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

const money = (value: number) => formatCurrency(value, props.obligation?.currency || breakdown.value?.rows[0]?.currency, true)

/** The components the employee was charged; the zero ones would only add noise. */
const bookedComponents = (row: ObligationBreakdown["rows"][number]) => Object.entries(row.components).filter(([, amount]) => amount)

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
