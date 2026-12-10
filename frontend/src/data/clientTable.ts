import { computed, ref, watch, type Ref } from "vue"

const SEARCH_DELAY_MS = 250
const PAGE_BUTTONS = 5

/**
 * Search, sorting and pages over rows that are already loaded.
 * `searchText` gives the text a row is found by; a value that is missing sorts as the lowest.
 */
export function useClientTable<T extends Record<string, any>>(rows: Ref<T[]>, searchText: (row: T) => string) {
	// What is typed, and the same once the typing pauses
	const search = ref("")
	const term = ref("")
	const sortKey = ref("")
	const sortOrder = ref<"asc" | "desc">("asc")
	const page = ref(1)
	const pageSize = ref(10)

	let timer: ReturnType<typeof setTimeout> | undefined
	watch(search, (value) => {
		clearTimeout(timer)
		timer = setTimeout(() => {
			term.value = value.trim().toLowerCase()
			page.value = 1
		}, SEARCH_DELAY_MS)
	})
	watch(pageSize, () => (page.value = 1))

	const filtered = computed(() => {
		const found = term.value ? rows.value.filter((row) => searchText(row).toLowerCase().includes(term.value)) : rows.value
		if (!sortKey.value) return found
		const direction = sortOrder.value === "asc" ? 1 : -1
		return [...found].sort((a, b) => direction * compare(a[sortKey.value], b[sortKey.value]))
	})
	const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize.value)))
	const pageRows = computed(() => filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
	/** At most five page numbers, around the current page. */
	const pages = computed(() => {
		const first = Math.max(1, Math.min(page.value - Math.floor(PAGE_BUTTONS / 2), pageCount.value - PAGE_BUTTONS + 1))
		return Array.from({ length: Math.min(PAGE_BUTTONS, pageCount.value) }, (_, index) => first + index)
	})
	watch(pageCount, (count) => (page.value = Math.min(page.value, count)))

	function toggleSort(key: string) {
		sortOrder.value = sortKey.value === key && sortOrder.value === "asc" ? "desc" : "asc"
		sortKey.value = key
	}

	/** New rows start unsorted and unsearched. */
	function reset() {
		clearTimeout(timer)
		search.value = term.value = sortKey.value = ""
		sortOrder.value = "asc"
		page.value = 1
	}

	return { search, sortKey, sortOrder, page, pageSize, filtered, pageRows, pageCount, pages, toggleSort, reset }
}

const empty = (value: any) => value === null || value === undefined || value === ""

/** Numbers by value, the rest as text; a missing value is the lowest. */
export function compare(a: any, b: any): number {
	if (empty(a) || empty(b)) return empty(a) === empty(b) ? 0 : empty(a) ? -1 : 1
	return typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b), undefined, { sensitivity: "base" })
}

/** `rows` sorted by `key`, or as they are without one. */
export function sortRows<T extends Record<string, any>>(rows: T[], key: string, order: "asc" | "desc"): T[] {
	if (!key) return rows
	const direction = order === "asc" ? 1 : -1
	return [...rows].sort((a, b) => direction * compare(a[key], b[key]))
}

/** The column a table is sorted by; choosing the same column again turns the order around. */
export function useSort(initial = "") {
	const field = ref(initial)
	const order = ref<"asc" | "desc">("asc")
	function toggle(key: string) {
		order.value = field.value === key && order.value === "asc" ? "desc" : "asc"
		field.value = key
	}
	return { field, order, toggle }
}
