// Only one holiday list per company is active. Saving an active list deactivates the company's other
// lists and applies it to all its employees (centhr.api.holiday_list.apply_active_list), so the save
// that makes a list active asks first.
frappe.ui.form.on("Holiday List", {
	refresh(frm) {
		frm._was_active = !frm.is_new() && !!frm.doc.is_active;
	},

	validate(frm) {
		if (!frm.doc.is_active || !frm.doc.company || frm._was_active || frm._apply_confirmed) return;
		frappe.validated = false;

		const company = frm.doc.company;
		frappe
			.xcall("centhr.api.holiday_list.get_activation_impact", {
				company,
				exclude: frm.is_new() ? null : frm.doc.name,
			})
			.then(({ current, employees }) => {
				const list = (frm.doc.holiday_list_name || frm.doc.name || __("This holiday list")).bold();
				let message = __("{0} becomes the active holiday list for {1} and is applied to all {2} employees of {1}.", [
					list,
					company.bold(),
					employees,
				]);
				if (current) message += " " + __("{0} is deactivated.", [current.bold()]);

				frappe.confirm(message, () => {
					frm._apply_confirmed = true;
					frm.save();
				});
			});
	},

	after_save(frm) {
		frm._apply_confirmed = false;
	},

	is_active(frm) {
		// A value set back after Cancel must not ask again
		if (frm._reverting_active) {
			frm._reverting_active = false;
			return;
		}
		const company = frm.doc.company;

		if (frm.doc.is_active) {
			// Making the list active is confirmed when it is saved
			if (!company) {
				frm._reverting_active = true;
				frm.set_value("is_active", 0);
				frappe.msgprint(__("Set a Company before you make this holiday list active"));
			}
			return;
		}

		frappe.confirm(
			__("{0} will have no active holiday list. Continue?", [(company || __("The company")).bold()]),
			() => {},
			() => {
				frm._reverting_active = true;
				frm.set_value("is_active", 1);
			}
		);
	},
});
