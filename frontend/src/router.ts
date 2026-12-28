import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router"
import { isLoggedIn, loadUser } from "@/data/session"
import { loadPermissions } from "@/data/permissions"

export const APP_DOCTYPES = ["Employee", "Department Transfer", "Leave Application", "Leave Allocation", "Leave Type", "Leave Policy", "Leave Policy Assignment", "Leave Period", "Attendance", "Attendance Request", "Employee Checkin", "Shift Type", "Shift Assignment", "Shift Assignment Tool", "Holiday List", "Department", "Employee Grade", "Designation", "Cost Center", "Channel", "Employment Type", "Gender", "Salary Structure Assignment", "Payroll Entry", "Salary Slip", "Salary Component", "Salary Structure", "Bulk Salary Structure Assignment", "Employee Advance", "Expense Claim", "IOU and Loans", "PMS Settings", "PMS Question", "PMS Question Trait", "KPI UOM", "KPI Template", "KPI Result", "PMS Employee Relationship", "PMS 360 Degree", "PMS Questionnaire", "PMS Form Allocation", "PMS Score Sheet"]

/** List, new and detail routes for one DocType page set. */
function docRoutes(path: string, name: string, list: () => Promise<any>, detail: () => Promise<any>) {
	return [
		{ path, name: `${name}List`, component: list },
		{ path: `${path}/new`, name: `${name}New`, component: detail, props: { name: null } },
		{ path: `${path}/:name`, name: `${name}Detail`, component: detail, props: true },
	]
}

const routes: RouteRecordRaw[] = [
	{
		path: "/login",
		name: "Login",
		component: () => import("@/pages/Login.vue"),
		meta: { public: true },
	},
	{
		path: "/architecture",
		name: "Architecture",
		component: () => import("@/pages/architecture/Architecture.vue"),
	},
	{
		path: "/",
		component: () => import("@/components/layout/AppLayout.vue"),
		children: [
			{ path: "", name: "Dashboard", component: () => import("@/pages/Dashboard.vue") },
			{ path: "notifications", name: "Notifications", component: () => import("@/pages/notifications/Notifications.vue") },
			{ path: "website", name: "Website", component: () => import("@/pages/website/Website.vue") },
			{ path: "org-master", name: "OrgMaster", component: () => import("@/pages/org-master/OrgMaster.vue") },
			{ path: "leaves", name: "Leaves", component: () => import("@/pages/leaves/Leaves.vue") },
			...docRoutes(
				"employees",
				"Employee",
				() => import("@/pages/employees/EmployeeList.vue"),
				() => import("@/pages/employees/EmployeeDetail.vue")
			),
			...docRoutes(
				"leave-applications",
				"LeaveApplication",
				() => import("@/pages/leave-applications/LeaveApplicationList.vue"),
				() => import("@/pages/leave-applications/LeaveApplicationDetail.vue")
			),
			...docRoutes(
				"leave-allocations",
				"LeaveAllocation",
				() => import("@/pages/leave-allocations/LeaveAllocationList.vue"),
				() => import("@/pages/leave-allocations/LeaveAllocationDetail.vue")
			),
			...docRoutes(
				"leave-types",
				"LeaveType",
				() => import("@/pages/leave-types/LeaveTypeList.vue"),
				() => import("@/pages/leave-types/LeaveTypeDetail.vue")
			),
			...docRoutes(
				"leave-periods",
				"LeavePeriod",
				() => import("@/pages/leave-periods/LeavePeriodList.vue"),
				() => import("@/pages/leave-periods/LeavePeriodDetail.vue")
			),
			...docRoutes(
				"leave-policies",
				"LeavePolicy",
				() => import("@/pages/leave-policies/LeavePolicyList.vue"),
				() => import("@/pages/leave-policies/LeavePolicyDetail.vue")
			),
			...docRoutes(
				"leave-policy-assignments",
				"LeavePolicyAssignment",
				() => import("@/pages/leave-policy-assignments/LeavePolicyAssignmentList.vue"),
				() => import("@/pages/leave-policy-assignments/LeavePolicyAssignmentDetail.vue")
			),
			...docRoutes(
				"attendance",
				"Attendance",
				() => import("@/pages/attendance/AttendanceList.vue"),
				() => import("@/pages/attendance/AttendanceDetail.vue")
			),
			...docRoutes(
				"attendance-requests",
				"AttendanceRequest",
				() => import("@/pages/attendance-requests/AttendanceRequestList.vue"),
				() => import("@/pages/attendance-requests/AttendanceRequestDetail.vue")
			),
			...docRoutes(
				"checkins",
				"EmployeeCheckin",
				() => import("@/pages/checkins/EmployeeCheckinList.vue"),
				() => import("@/pages/checkins/EmployeeCheckinDetail.vue")
			),
			...docRoutes(
				"shifts",
				"ShiftType",
				() => import("@/pages/shifts/ShiftTypeList.vue"),
				() => import("@/pages/shifts/ShiftTypeDetail.vue")
			),
			...docRoutes(
				"shift-assignments",
				"ShiftAssignment",
				() => import("@/pages/shift-assignments/ShiftAssignmentList.vue"),
				() => import("@/pages/shift-assignments/ShiftAssignmentDetail.vue")
			),
			...docRoutes(
				"holiday-lists",
				"HolidayList",
				() => import("@/pages/holiday-lists/HolidayListList.vue"),
				() => import("@/pages/holiday-lists/HolidayListDetail.vue")
			),
			...docRoutes(
				"department-transfers",
				"DepartmentTransfer",
				() => import("@/pages/department-transfers/DepartmentTransferList.vue"),
				() => import("@/pages/department-transfers/DepartmentTransferDetail.vue")
			),
			...docRoutes(
				"departments",
				"Department",
				() => import("@/pages/departments/DepartmentList.vue"),
				() => import("@/pages/departments/DepartmentDetail.vue")
			),
			...docRoutes(
				"grades",
				"EmployeeGrade",
				() => import("@/pages/grades/EmployeeGradeList.vue"),
				() => import("@/pages/grades/EmployeeGradeDetail.vue")
			),
			...docRoutes(
				"designations",
				"Designation",
				() => import("@/pages/designations/DesignationList.vue"),
				() => import("@/pages/designations/DesignationDetail.vue")
			),
			...docRoutes(
				"cost-centers",
				"CostCenter",
				() => import("@/pages/cost-centers/CostCenterList.vue"),
				() => import("@/pages/cost-centers/CostCenterDetail.vue")
			),
			...docRoutes(
				"channels",
				"Channel",
				() => import("@/pages/channels/ChannelList.vue"),
				() => import("@/pages/channels/ChannelDetail.vue")
			),
			...docRoutes(
				"employment-types",
				"EmploymentType",
				() => import("@/pages/employment-types/EmploymentTypeList.vue"),
				() => import("@/pages/employment-types/EmploymentTypeDetail.vue")
			),
			...docRoutes(
				"genders",
				"Gender",
				() => import("@/pages/genders/GenderList.vue"),
				() => import("@/pages/genders/GenderDetail.vue")
			),
			...docRoutes(
				"salary-structure-assignments",
				"SalaryStructureAssignment",
				() => import("@/pages/salary-structure-assignments/SalaryStructureAssignmentList.vue"),
				() => import("@/pages/salary-structure-assignments/SalaryStructureAssignmentDetail.vue")
			),
			{
				path: "shift-assignment-tool",
				name: "ShiftAssignmentTool",
				component: () => import("@/pages/shift-assignment-tool/ShiftAssignmentTool.vue"),
			},
			{
				path: "bulk-salary-structure-assignment",
				name: "BulkSalaryStructureAssignment",
				component: () => import("@/pages/bulk-salary-structure-assignment/BulkSalaryStructureAssignment.vue"),
			},
			{ path: "payroll-processing", redirect: { name: "PayrollEntryList" } },
			...docRoutes(
				"payroll-processing/payroll-entries",
				"PayrollEntry",
				() => import("@/pages/payroll-processing/PayrollDashboard.vue"),
				() => import("@/pages/payroll-processing/PayrollEntryDetail.vue")
			),
			...docRoutes(
				"payroll-processing/salary-slips",
				"SalarySlip",
				() => import("@/pages/payroll-processing/SalarySlipList.vue"),
				() => import("@/pages/payroll-processing/SalarySlipDetail.vue")
			),
			...docRoutes(
				"salary-components",
				"SalaryComponent",
				() => import("@/pages/salary-components/SalaryComponentList.vue"),
				() => import("@/pages/salary-components/SalaryComponentDetail.vue")
			),
			...docRoutes(
				"salary-structures",
				"SalaryStructure",
				() => import("@/pages/salary-structures/SalaryStructureList.vue"),
				() => import("@/pages/salary-structures/SalaryStructureDetail.vue")
			),
			{
				path: "iou/dashboard",
				name: "IOUDashboard",
				component: () => import("@/pages/iou/IOUDashboard.vue"),
			},
			{ path: "pms/kpi-dashboard", name: "KpiDashboard", component: () => import("@/pages/pms/kpi/KpiDashboard.vue") },
			// A KPI Result is made by submitting a KPI Template, so it has no "new" page
			{ path: "pms/kpi-results", name: "KpiResultList", component: () => import("@/pages/pms/kpi/KpiResultList.vue") },
			{
				path: "pms/kpi-results/:name",
				name: "KpiResultDetail",
				component: () => import("@/pages/pms/kpi/KpiResultDetail.vue"),
				props: true,
			},
			...docRoutes(
				"pms/kpi-templates",
				"KpiTemplate",
				() => import("@/pages/pms/kpi/KpiTemplateList.vue"),
				() => import("@/pages/pms/kpi/KpiTemplateDetail.vue")
			),
			...docRoutes(
				"pms/360-setup",
				"Pms360",
				() => import("@/pages/pms/review/Pms360List.vue"),
				() => import("@/pages/pms/review/Pms360Detail.vue")
			),
			{ path: "pms/create-form", name: "CreatePmsForm", component: () => import("@/pages/pms/review/CreatePmsForm.vue") },
			// Questionnaires are made on Create PMS Form, so the list has no "new" page
			{ path: "pms/questionnaires", name: "PmsQuestionnaireList", component: () => import("@/pages/pms/review/FormDashboard.vue") },
			{
				path: "pms/questionnaires/:name",
				name: "PmsQuestionnaireDetail",
				component: () => import("@/pages/pms/review/PmsQuestionnaireDetail.vue"),
				props: true,
			},
			{ path: "pms/review-status", name: "PmsReviewStatus", component: () => import("@/pages/pms/review/ReviewStatus.vue") },
			// Every employee's start page for the 360 reviews asked of them
			{ path: "pms/feedback", name: "Feedback360", component: () => import("@/pages/pms/review/FeedbackHome.vue") },
			{ path: "pms/reviews", name: "MyReviews", component: () => import("@/pages/pms/review/MyReviews.vue") },
			{
				path: "pms/reviews/:allocation",
				name: "ReviewForm",
				component: () => import("@/pages/pms/review/ReviewForm.vue"),
				props: true,
			},
			{ path: "pms/overall-scores", name: "OverallScores", component: () => import("@/pages/pms/results/OverallScores.vue") },
			...docRoutes(
				"pms/score-sheets",
				"PmsScoreSheet",
				() => import("@/pages/pms/results/ScoreSheetList.vue"),
				() => import("@/pages/pms/results/ScoreSheetDetail.vue")
			),
			...docRoutes(
				"pms/relationships",
				"PmsRelationship",
				() => import("@/pages/pms/relationships/PmsRelationshipList.vue"),
				() => import("@/pages/pms/relationships/PmsRelationshipDetail.vue")
			),
			...docRoutes(
				"pms/settings",
				"PmsSettings",
				() => import("@/pages/pms/settings/PmsSettingsList.vue"),
				() => import("@/pages/pms/settings/PmsSettingsDetail.vue")
			),
			...docRoutes(
				"pms/questions",
				"PmsQuestion",
				() => import("@/pages/pms/questions/PmsQuestionList.vue"),
				() => import("@/pages/pms/questions/PmsQuestionDetail.vue")
			),
			...docRoutes(
				"pms/question-traits",
				"PmsQuestionTrait",
				() => import("@/pages/pms/question-traits/PmsQuestionTraitList.vue"),
				() => import("@/pages/pms/question-traits/PmsQuestionTraitDetail.vue")
			),
			...docRoutes(
				"pms/kpi-uoms",
				"KpiUom",
				() => import("@/pages/pms/kpi-uoms/KpiUomList.vue"),
				() => import("@/pages/pms/kpi-uoms/KpiUomDetail.vue")
			),
			{ path: "reports", name: "Reports", component: () => import("@/pages/reports/Reports.vue") },
			{
				path: "reports/employee-leave-balance",
				name: "EmployeeLeaveBalance",
				component: () => import("@/pages/reports/EmployeeLeaveBalance.vue"),
			},
			{ path: "reports/salary-register", name: "SalaryRegister", component: () => import("@/pages/reports/SalaryRegister.vue") },
		] as RouteRecordRaw[],
	},
	{ path: "/:pathMatch(.*)*", redirect: "/" },
]

const router = createRouter({
	history: createWebHistory("/centhr"),
	routes,
})

router.beforeEach(async (to) => {
	if (to.meta.public) {
		if (to.name === "Login" && isLoggedIn()) {
			return safeRedirect(to.query.redirect)
		}
		return true
	}
	if (!isLoggedIn()) {
		return { name: "Login", query: to.fullPath !== "/" ? { redirect: to.fullPath } : {} }
	}
	await loadUser()
	if (!isLoggedIn()) {
		return { name: "Login", query: { expired: "1", redirect: to.fullPath } }
	}
	await loadPermissions(APP_DOCTYPES).catch(() => undefined)
	return true
})

/** Only follow redirects to paths inside CentHR. */
export function safeRedirect(value: unknown): string {
	const path = typeof value === "string" ? value : ""
	return path.startsWith("/") && !path.startsWith("//") && !path.startsWith("/login") ? path : "/"
}

export default router
