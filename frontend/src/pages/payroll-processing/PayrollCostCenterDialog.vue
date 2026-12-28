<template>
	<Dialog v-model:open="open" title="Choose the payroll cost center" size="lg">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				{{ company }} has no default payroll cost center. Choose the one this payroll is booked to. The company's own default is often
				the main cost center, which the company's site does not accept for payroll.
			</p>
			<LinkField v-model="costCenter" doctype="Cost Center" label="Payroll cost center" required size="md" :filters="{ company, is_group: 0 }" />
			<div v-if="canSave" class="rounded-4 border border-ch-line px-3 py-2.5">
				<Switch v-model="remember" label="Make it the company's default" description="Saved in CentHr Settings, so payroll is not asked for it again." />
			</div>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Continue" :disabled="!costCenter" :loading="saving" @click="choose" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue"
import { Button, Dialog, Switch } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import { setPayrollCostCenter } from "@/data/payrollDashboard"

/** Asked at Generate when CentHr Settings names no payroll cost center for the company. */
const props = defineProps<{ company: string; canSave: boolean }>()
const emit = defineEmits<{ chosen: [costCenter: string] }>()
const open = defineModel<boolean>("open", { default: false })

const costCenter = ref("")
const remember = ref(true)
const saving = ref(false)

watch(open, (value) => {
	if (value) costCenter.value = ""
})

async function choose() {
	saving.value = true
	try {
		if (props.canSave && remember.value) await setPayrollCostCenter(props.company, costCenter.value)
		open.value = false
		emit("chosen", costCenter.value)
	} finally {
		saving.value = false
	}
}
</script>
