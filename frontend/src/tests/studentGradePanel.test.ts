/**
 * StudentGradePanel.vue — the student's own course grade summary.
 *
 * get_member_grade never leaks the answer key or other members' data: it only
 * carries the current member's percentage/grade/pass and the category
 * breakdown. This tests what the panel renders from that payload.
 */
import { describe, it, expect, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import StudentGradePanel from '@/components/StudentGradePanel.vue'

const h = vi.hoisted(() => ({
	gradePayload: null as unknown,
}))

vi.mock('frappe-ui', () => ({
	Badge: { template: '<span class="badge-stub"><slot /></span>' },
	createResource: () => ({
		data: h.gradePayload,
		loading: false,
		fetch: vi.fn(),
		reload: vi.fn(),
	}),
}))

vi.stubGlobal('__', (s: string) => s)
// @ts-expect-error augmenting String for the test runtime
String.prototype.format = function (...args: string[]) {
	return this.replace(/\{(\d+)\}/g, (_: string, i: string) => String(args[i]))
}
window.matchMedia ??= (() => ({
	matches: false,
	addEventListener: () => {},
	removeEventListener: () => {},
})) as unknown as typeof window.matchMedia

const MEMBER_GRADE = {
	enabled: true,
	grace_period_minutes: 5,
	grade_bands: [
		{ min_percent: 0, max_percent: 69, grade: 'Fail', is_pass: false },
		{ min_percent: 70, max_percent: 100, grade: 'Pass', is_pass: true },
	],
	percentage: 21.25,
	grade: 'Fail',
	is_pass: false,
	categories: [
		{
			title: 'Homework',
			abbreviation: 'HW',
			weight: 25,
			average: 55,
			eligible: 1,
			kept_count: 1,
			dropped_count: 0,
			records: [],
		},
		{
			title: 'Quizzes',
			abbreviation: 'QZ',
			weight: 25,
			average: 30,
			eligible: 2,
			kept_count: 1,
			dropped_count: 1,
			records: [],
		},
	],
}

const mountPanel = () =>
	mount(StudentGradePanel, {
		props: { courseName: 'course-data-privacy' },
		global: { mocks: { __: (s: string) => s } },
	})

describe('StudentGradePanel', () => {
	it('renders percentage, grade, pass state and per-category breakdown', async () => {
		h.gradePayload = MEMBER_GRADE
		const wrapper = mountPanel()
		await flushPromises()

		expect(wrapper.text()).toContain('21.25%')
		expect(wrapper.text()).toContain('Fail')
		expect(wrapper.text()).toContain('Homework')
		expect(wrapper.text()).toContain('Quizzes')
		expect(wrapper.text()).toContain('25%')
		expect(wrapper.text()).toContain('1 / 2')
		expect(wrapper.text()).toContain('1')
	})

	it('shows a placeholder when there is no grade yet', async () => {
		h.gradePayload = { enabled: true, grace_period_minutes: 0, grade_bands: [] }
		const wrapper = mountPanel()
		await flushPromises()

		expect(wrapper.text()).toContain('No grade yet')
	})

	it('marks a passing grade green-side (text Pass)', async () => {
		h.gradePayload = {
			...MEMBER_GRADE,
			percentage: 85.5,
			grade: 'Pass',
			is_pass: true,
		}
		const wrapper = mountPanel()
		await flushPromises()

		expect(wrapper.text()).toContain('85.50%')
		expect(wrapper.text()).toContain('Pass')
	})
})