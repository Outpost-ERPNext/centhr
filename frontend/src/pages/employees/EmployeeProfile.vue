<template>
	<div class="flex flex-col gap-6">
		<div v-if="loading && !profile" class="flex justify-center py-10">
			<LoadingIndicator class="size-5 text-ch-ink-3" />
		</div>
		<div v-else-if="failed" class="flex flex-col items-center gap-3 py-10 text-center">
			<p class="text-[13px] text-ch-ink-2">Could not load the profile.</p>
			<Button label="Try again" icon-left="lucide-refresh-cw" @click="load" />
		</div>

		<template v-else-if="profile">
			<section class="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-2">
				<div v-for="item in cardItems" :key="item.label" class="flex min-w-0 flex-col gap-0.5 rounded-3 bg-ch-subtle px-3 py-2">
					<span class="text-[12px] text-ch-ink-3">{{ item.label }}</span>
					<RouterLink
						v-if="item.route"
						:to="item.route"
						class="truncate text-[13.5px] text-ch-ink underline decoration-ch-line-2 underline-offset-2 hover:decoration-ch-ink"
					>
						{{ item.value }}
					</RouterLink>
					<span v-else class="truncate text-[13.5px] text-ch-ink" :title="item.value">{{ item.value }}</span>
				</div>
			</section>

			<section v-for="(section, i) in profile.sections" :key="i">
				<h3 class="mb-3 text-[13px] font-medium text-ch-ink-2">{{ section.title || section.type }}</h3>
				<div v-if="section.type === 'Tags'" class="flex flex-wrap gap-1.5">
					<span v-for="tag in section.content" :key="tag" class="rounded-full bg-ch-subtle px-2.5 py-0.5 text-[12.5px] text-ch-ink-2">
						{{ tag }}
					</span>
				</div>
				<div v-else-if="section.type === 'Links'" class="flex flex-col gap-1">
					<a
						v-for="(link, li) in section.content"
						:key="li"
						:href="linkUrl(link)"
						target="_blank"
						rel="noopener noreferrer"
						class="truncate text-[13px] text-ch-ink underline decoration-ch-line-2 underline-offset-2 hover:decoration-ch-ink"
					>
						{{ linkLabel(link) }}
					</a>
				</div>
				<div v-else-if="section.type === 'Photos'" class="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-2">
					<img
						v-for="(photo, pi) in section.content"
						:key="pi"
						:src="linkUrl(photo)"
						:alt="linkLabel(photo)"
						class="aspect-square w-full rounded-4 object-cover"
					/>
				</div>
				<p v-else class="whitespace-pre-wrap text-[13.5px] text-ch-ink">{{ section.content }}</p>
			</section>

			<template v-if="profile.private">
				<p v-if="profile.private.bank_request" class="rounded-4 border border-ch-line px-4 py-3 text-[13px] text-ch-ink-2">
					A change to the bank details is waiting for review.
				</p>
				<section v-for="group in privateGroups" :key="group.label">
					<h3 class="mb-3 text-[13px] font-medium text-ch-ink-2">{{ group.label }}</h3>
					<div class="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-2">
						<div
							v-for="item in group.items"
							:key="item.fieldname"
							class="flex min-w-0 flex-col gap-0.5 rounded-3 bg-ch-subtle px-3 py-2"
							:class="item.long ? 'col-span-full' : ''"
						>
							<span class="text-[12px] text-ch-ink-3">{{ item.label }}</span>
							<span class="text-[13.5px] text-ch-ink" :class="item.long ? 'whitespace-pre-wrap' : 'truncate'" :title="item.value">
								{{ item.value || "—" }}
							</span>
						</div>
					</div>
				</section>

				<section>
					<h3 class="mb-3 text-[13px] font-medium text-ch-ink-2">Assets</h3>
					<div v-if="profile.private.assets.length" class="flex flex-col">
						<div
							v-for="asset in profile.private.assets"
							:key="asset.name"
							class="flex items-center gap-3 border-b border-ch-line py-2 text-[13px] last:border-0"
						>
							<span class="min-w-0 flex-1 truncate">
								<span class="font-medium text-ch-ink">{{ asset.asset_name || asset.item_name || asset.name }}</span>
								<span class="text-ch-ink-3"> · {{ asset.name }}</span>
							</span>
							<span v-if="asset.asset_category" class="shrink-0 text-ch-ink-3">{{ asset.asset_category }}</span>
							<span v-if="asset.since" class="w-28 shrink-0 text-right tabular-nums text-ch-ink-3">Since {{ formatDateShort(asset.since) }}</span>
						</div>
					</div>
					<p v-else class="text-[13px] text-ch-ink-3">No assets assigned.</p>
				</section>

				<section>
					<h3 class="mb-3 text-[13px] font-medium text-ch-ink-2">Documents</h3>
					<div v-if="profile.private.documents.length" class="flex flex-col">
						<div
							v-for="(document, di) in profile.private.documents"
							:key="di"
							class="flex items-center gap-3 border-b border-ch-line py-2 text-[13px] last:border-0"
						>
							<span class="min-w-0 flex-1 truncate">
								<a
									v-if="document.attachment"
									:href="document.attachment"
									target="_blank"
									rel="noopener noreferrer"
									class="font-medium text-ch-ink underline decoration-ch-line-2 underline-offset-2 hover:decoration-ch-ink"
								>
									{{ document.document_type }}
								</a>
								<span v-else class="font-medium text-ch-ink">{{ document.document_type }}</span>
								<span v-if="document.document_number" class="text-ch-ink-3"> · {{ document.document_number }}</span>
							</span>
							<span v-if="document.expiry_date" class="shrink-0 tabular-nums text-ch-ink-3">
								Expires {{ formatDateShort(document.expiry_date) }}
							</span>
							<StatusBadge v-if="document.status" :status="document.status" />
						</div>
					</div>
					<p v-else class="text-[13px] text-ch-ink-3">No documents.</p>
				</section>
			</template>
		</template>
	</div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, LoadingIndicator } from "frappe-ui"
import StatusBadge from "@/components/StatusBadge.vue"
import { api } from "@/data/api"
import { fieldLabel, getField } from "@/data/meta"
import { displayValue, formatDateShort, formatNumber } from "@/utils/format"
import { routeFor } from "@/utils/routes"

/** The Employee "Profile" tab (employee_profile), drawn from the data of the HRMS Employee Profile page. */
const props = defineProps<{ doc: Record<string, any> }>()

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
const GROUPS: [key: string, label: string][] = [
	["personal", "Personal"],
	["contact", "Contact"],
	["emergency", "Emergency Contact"],
	["employment", "Employment"],
	["bank", "Bank"],
]
const LONG_TYPES = ["Small Text", "Text", "Long Text", "Text Editor"]

interface Profile {
	card: {
		id: string
		name: string
		designation?: string
		department?: string
		branch?: string
		company?: string
		email?: string
		manager?: { id: string; name: string } | null
		reports: number
		tenure?: { years?: number; months?: number; days?: number } | null
		birthday?: { month: number; day: number } | null
	}
	sections: { type: string; title?: string; content: any }[]
	private?: Record<string, any> & {
		assets: { name: string; asset_name?: string; item_name?: string; asset_category?: string; since?: string }[]
		documents: { document_type: string; attachment?: string; document_number?: string; expiry_date?: string; status?: string }[]
		bank_request?: unknown
	}
}

const profile = ref<Profile | null>(null)
const loading = ref(false)
const failed = ref(false)

const cardItems = computed(() => {
	const card = profile.value?.card
	if (!card) return []
	const items: { label: string; value: string; route?: string }[] = [
		{ label: "Designation", value: card.designation || "" },
		{ label: "Department", value: card.department || "" },
		{ label: "Branch", value: card.branch || "" },
		{ label: "Company", value: card.company || "" },
		{ label: "Company Email", value: card.email || "" },
		{
			label: "Reports To",
			value: card.manager?.name || "",
			route: card.manager ? routeFor("Employee", card.manager.id) || undefined : undefined,
		},
		{ label: "Direct Reports", value: card.reports ? formatNumber(card.reports) : "" },
		{ label: "With the company for", value: tenure(card.tenure) },
		{ label: "Birthday", value: card.birthday ? `${card.birthday.day} ${MONTHS[card.birthday.month - 1]}` : "" },
	]
	return items.filter((item) => item.value)
})

/** The private groups, labelled from the Employee DocType, so they follow its fields. */
const privateGroups = computed(() => {
	const data = profile.value?.private
	if (!data) return []
	return GROUPS.filter(([key]) => data[key] && typeof data[key] === "object").map(([key, label]) => ({
		label,
		items: Object.entries(data[key] as Record<string, any>).map(([fieldname, value]) => {
			const field = getField("Employee", fieldname)
			return {
				fieldname,
				label: fieldLabel("Employee", fieldname),
				value: value === null || value === undefined ? "" : String(displayValue(value, field?.fieldtype)),
				long: !!field && LONG_TYPES.includes(field.fieldtype),
			}
		}),
	}))
})

function tenure(t: Profile["card"]["tenure"]) {
	if (!t) return ""
	if (t.years) return `${t.years} ${t.years === 1 ? "year" : "years"}`
	if (t.months) return `${t.months} ${t.months === 1 ? "month" : "months"}`
	return t.days ? `${t.days} ${t.days === 1 ? "day" : "days"}` : ""
}

function linkUrl(item: any): string {
	const url = typeof item === "string" ? item : item?.url || item?.link || item?.image || ""
	// Only web links and site files; never javascript: or other schemes
	return /^(https?:\/\/|\/)/i.test(url) ? url : ""
}

function linkLabel(item: any): string {
	return typeof item === "string" ? item : item?.label || item?.title || item?.caption || item?.url || ""
}

async function load() {
	const employee = props.doc.name
	if (!employee) return
	loading.value = true
	failed.value = false
	try {
		const res = await api<Profile>("hrms.hr.page.employee_profile.employee_profile.get_profile", { employee }, { silent: true })
		if (employee === props.doc.name) profile.value = res
	} catch {
		failed.value = true
	} finally {
		loading.value = false
	}
}

watch(() => props.doc.name, load, { immediate: true })
</script>
