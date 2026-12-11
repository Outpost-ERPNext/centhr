import { defineAsyncComponent, type Component } from "vue"
import { NO_VALUE_TYPES, type DocField, type LayoutTab } from "@/data/meta"

/**
 * CentHR's view of fields that Desk fills with a script, such as HTML and Vue Component fields.
 * Keyed "DocType.fieldname". A widget gets the `doc` prop and shows wherever the field is placed
 * in the DocType, so its tab, section and order follow the backend.
 */
const WIDGETS: Record<string, Component> = {
	"Employee.overview_html": defineAsyncComponent(() => import("@/pages/employees/EmployeeOverview.vue")),
	"Employee.employee_profile": defineAsyncComponent(() => import("@/pages/employees/EmployeeProfile.vue")),
}

export function widgetFor(doctype: string, field: DocField): Component | undefined {
	return WIDGETS[`${doctype}.${field.fieldname}`]
}

/** A tab the read view shows: one with a field that holds a value, or with a widget. */
export function tabHasContent(doctype: string, tab: LayoutTab): boolean {
	return tab.sections.some((s) =>
		s.columns.some((c) => c.some((f) => !f.hidden && (!NO_VALUE_TYPES.includes(f.fieldtype) || !!widgetFor(doctype, f))))
	)
}
