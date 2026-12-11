import { api } from "./api"
import { getMeta } from "./meta"

/**
 * fetch_from of the Desk form: when a link field changes, the fields that fetch from it take the
 * linked record's values, such as an employee's name, department and company. A field marked
 * fetch_if_empty keeps a value it already has. Fetched links fetch in turn.
 */
export async function fetchLinked(doctype: string, doc: Record<string, any>, linkField: string): Promise<void> {
	const fields = getMeta(doctype)?.fields || []
	const link = fields.find((f) => f.fieldname === linkField && f.fieldtype === "Link" && f.options)
	const targets = fields.filter((f) => f.fetch_from?.startsWith(`${linkField}.`))
	if (!link || !targets.length) return

	const value = doc[linkField]
	let fetched: Record<string, any> = {}
	if (value) {
		const sources = [...new Set(targets.map((f) => f.fetch_from!.split(".")[1]))]
		// Frappe whitelists this method for GET only
		const res = await api<Record<string, any>>(
			"frappe.client.validate_link_and_fetch",
			{ doctype: link.options, docname: value, fields_to_fetch: sources },
			{ silent: true, get: true }
		).catch(() => null)
		// The link changed again while this was on its way; the later fetch fills the form.
		// A failed fetch keeps the values the form has, which the page may have set itself.
		if (doc[linkField] !== value || !res) return
		fetched = res
	}
	for (const target of targets) {
		if (target.fetch_if_empty && doc[target.fieldname]) continue
		const next = fetched[target.fetch_from!.split(".")[1]] ?? null
		if (doc[target.fieldname] === next) continue
		doc[target.fieldname] = next
		await fetchLinked(doctype, doc, target.fieldname)
	}
}
