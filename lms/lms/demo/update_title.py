import frappe
def update_title():
    frappe.db.set_single_value("Website Settings", "app_name", "Proteccio Data")
    frappe.db.commit()
