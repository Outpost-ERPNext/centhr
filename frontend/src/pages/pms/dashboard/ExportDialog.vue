<template>
	<Dialog v-model:open="open" title="Export" size="sm">
		<FormControl v-model="fileType" type="select" label="Export Type" :options="['PDF', 'Excel']" required />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Submit" :loading="busy" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { ref } from "vue"
import { Button, Dialog, FormControl } from "frappe-ui"

/** Asks for the file type, then lets the page download its table with the filters in force. */
const props = defineProps<{ download: (fileType: string) => Promise<unknown> }>()
const open = defineModel<boolean>("open", { default: false })

const fileType = ref("PDF")
const busy = ref(false)

async function submit() {
	busy.value = true
	try {
		await props.download(fileType.value)
		open.value = false
	} catch {
		// downloadFile already showed the server's message
	} finally {
		busy.value = false
	}
}
</script>
