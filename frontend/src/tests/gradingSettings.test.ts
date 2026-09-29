/**
 * GradingSettings.vue — the course grading configuration editor + gradebook.
 *
 * Guards the spec's non-negotiables:
 * - invalid configurations are rejected client-side (weights must total 100%,
 *   droppable <= total, min < max, at least one pass band) and never sent
 * - a valid config is saved as JSON strings with grace period and enabled flag
 * - the gradebook loads, records are updated/deleted, and manual records are
 *   added for a member
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import GradingSettings from '@/components/GradingSettings.vue'

const h = vi.hoisted(() => ({
	call: vi.fn(),
	gradebookReload: vi.fn(),
	toastSuccess: vi.fn(),
	toastError: vi.fn(),
}))

vi.mock('@/components/Controls/BooleanSwitch.vue', () => ({
	default: {
		props: ['modelValue'],
		emits: ['update:modelValue'],
		template:
			'<input type="checkbox" class="switch-stub" :checked="modelValue" @change="$emit(\'update:modelValue\', $event.target.checked)" />',
	},
}))

vi.mock('frappe-ui', () => ({
	Badge: { template: '<span class="badge-stub"><slot /></span>' },
	Button: {
		template:
			'<button type="button" class="btn-stub" :disabled="loading"><slot /></button>',
	},
	FormControl: {
		props: ['modelValue', 'label', 'type', 'options'],
		emits: ['update:modelValue'],
		template: `<div class="fc-stub" :data-label="label">
			<label>{{ label }}</label>
			<select v-if="type === 'select'" :value="modelValue" @change="$emit('update:modelValue', $event.target.value)">
				<option v-for="o in options || []" :value="o.value ?? o">{{ o.label ?? o }}</option>
			</select>
			<textarea v-else-if="type === 'textarea'" :value="modelValue" @input="$emit('update:modelValue', $event.target.value)" />
			<input v-else :type="type || 'text'" :value="modelValue" @input="$emit('update:modelValue', $event.target.value)" />
		</div>`,
	},
	call: h.call,
	toast: { success: (...a) => h.toastSuccess(...a), error: (...a) => h.toastError(...a) },
	createResource: () => ({
		data: {
			course: 'C',
			grading_enabled: true,
			rows: [
				{
					member: 'a@b.c',
					full_name: 'Alice',
					percentage: 21.25,
					grade: 'Pass',
					is_pass: true,
					records: [
						{
							name: 'REC-1',
							assignment_type_title: 'Homework',
							assignment_title: 'HW1',
							score: 55,
							max_score: 100,
							percentage: 55,
							submission_status: 'Submitted',
							is_dropped: false,
							source: 'Assignment',
							feedback: null,
							submitted_on: null,
						},
					],
				},
			],
		},
		loading: false,
		reload: h.gradebookReload,
	}),
}))

const CONFIG_PAYLOAD = {
	grading_enabled: true,
	grace_period_minutes: 5,
	// is_pass arrives as 0/1 from get_course_grading; loadConfig coerces to
	// booleans, so a saved payload round-trips these as false/true.
	grade_bands: [
		{ min_percent: 0, max_percent: 69, grade: 'Fail', is_pass: false },
		{ min_percent: 70, max_percent: 100, grade: 'Pass', is_pass: true },
	],
	assignment_types: [
		{ name: 'AT-1', title: 'Homework', abbreviation: 'HW', weight: 25, total_count: 1, droppable_count: 0 },
		{ name: 'AT-2', title: 'Quizzes', abbreviation: 'QZ', weight: 25, total_count: 2, droppable_count: 1 },
		{ name: 'AT-3', title: 'Lab', abbreviation: 'LB', weight: 20, total_count: 1, droppable_count: 0 },
		{ name: 'AT-4', title: 'Final Exam', abbreviation: 'FE', weight: 30, total_count: 1, droppable_count: 0 },
	],
}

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

const mountGS = () =>
	mount(GradingSettings, {
		props: { courseName: 'course-data-privacy' },
		global: { mocks: { __: (s: string) => s } },
	})

const findSaveCall = () =>
	h.call.mock.calls.find((c) => c[0] === 'lms.lms.grading.save_course_grading')

const buttonsByText = (wrapper: ReturnType<typeof mountGS>, text: string) =>
	wrapper
		.findAll('button.btn-stub')
		.filter((b) => b.text().trim() === text)

describe('GradingSettings configuration editor', () => {
	beforeEach(() => {
		h.call.mockReset()
		h.toastError.mockReset()
		h.toastSuccess.mockReset()
		h.gradebookReload.mockReset()
		h.call.mockResolvedValue(CONFIG_PAYLOAD)
	})

	it('loads the saved configuration', async () => {
		const wrapper = mountGS()
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith('lms.lms.grading.get_course_grading', {
			course: 'course-data-privacy',
		})
		expect(wrapper.text()).toContain('Weights: 100%')
		// 4 assignment type rows + 2 band rows.
		expect(wrapper.findAll('.type-input')).toHaveLength(4 * 5 + 2 * 3)
		// Grace period field is present.
		expect(wrapper.findAll('.fc-stub')[0].text()).toContain('Grace period')
	})

	it('rejects a configuration whose weights do not total 100%', async () => {
		const wrapper = mountGS()
		await flushPromises()

		// First number input in the types table is the Homework weight.
		const numbers = wrapper.findAll('input[type="number"]')
		await numbers[1].setValue(10)
		await flushPromises()

		expect(wrapper.text()).toContain('must total 100%')

		await buttonsByText(wrapper, 'Save Grading Config')[0].trigger('click')
		await flushPromises()
		expect(h.toastError).toHaveBeenCalled()
		expect(findSaveCall()).toBeUndefined()
	})

	it('rejects droppable > total', async () => {
		const wrapper = mountGS()
		await flushPromises()

		const numbers = wrapper.findAll('input[type="number"]')
		// HW row: weight(1), total(2), droppable(3).
		await numbers[3].setValue(3)
		await flushPromises()
		expect(wrapper.text()).toContain('droppable count cannot exceed the total count')
	})

	it('rejects a band whose min >= max', async () => {
		const wrapper = mountGS()
		await flushPromises()

		const numbers = wrapper.findAll('input[type="number"]')
		// Band inputs come after the 12 type inputs (grace + 4x3). First band
		// min/max: indices 13 and 14.
		await numbers[13].setValue(90)
		await flushPromises()
		expect(wrapper.text()).toContain('minimum must be less than maximum')
	})

	it('saves a valid configuration with JSON serialized bands and types', async () => {
		const wrapper = mountGS()
		await flushPromises()

		await buttonsByText(wrapper, 'Save Grading Config')[0].trigger('click')
		await flushPromises()

		const saveCall = findSaveCall()
		expect(saveCall).toBeDefined()
		const [, params] = saveCall!
		expect(params.course).toBe('course-data-privacy')
		expect(params.grading_enabled).toBe(true)
		expect(params.grace_period_minutes).toBe(5)
		expect(JSON.parse(params.grade_bands)).toEqual(CONFIG_PAYLOAD.grade_bands)
		expect(JSON.parse(params.assignment_types)).toEqual([
			{ title: 'Homework', abbreviation: 'HW', weight: 25, total_count: 1, droppable_count: 0 },
			{ title: 'Quizzes', abbreviation: 'QZ', weight: 25, total_count: 2, droppable_count: 1 },
			{ title: 'Lab', abbreviation: 'LB', weight: 20, total_count: 1, droppable_count: 0 },
			{ title: 'Final Exam', abbreviation: 'FE', weight: 30, total_count: 1, droppable_count: 0 },
		])
		expect(h.toastSuccess).toHaveBeenCalledWith('Grading configuration saved')
		expect(h.gradebookReload).toHaveBeenCalled()
	})
})

describe('GradingSettings gradebook', () => {
	beforeEach(() => {
		h.call.mockReset()
		h.gradebookReload.mockReset()
		h.call.mockResolvedValue(CONFIG_PAYLOAD)
	})

	it('lists members with computed grade and expands records', async () => {
		const wrapper = mountGS()
		await flushPromises()

		expect(wrapper.text()).toContain('Alice')
		expect(wrapper.text()).toContain('21.25%')
		expect(wrapper.text()).toContain('Pass')

		await buttonsByText(wrapper, 'Records')[0].trigger('click')
		await flushPromises()

		expect(wrapper.text()).toContain('HW1')
		expect(wrapper.text()).toContain('55.00%')
	})

	it('updates a record score through save_assignment_record', async () => {
		const wrapper = mountGS()
		await flushPromises()
		await buttonsByText(wrapper, 'Records')[0].trigger('click')
		await flushPromises()

		const recordInputs = wrapper.findAll('input.record-input')
		await recordInputs[0].setValue(80)
		await buttonsByText(wrapper, 'Save')[0].trigger('click')
		await flushPromises()

		const updateCall = h.call.mock.calls.find(
			(c) => c[0] === 'lms.lms.grading.save_assignment_record'
		)
		expect(updateCall).toBeDefined()
		expect(updateCall![1].course).toBe('course-data-privacy')
		expect(updateCall![1].member).toBe('a@b.c')
		expect(JSON.parse(updateCall![1].record)).toMatchObject({
			name: 'REC-1',
			score: 80,
			max_score: 100,
		})
		expect(h.gradebookReload).toHaveBeenCalled()
	})

	it('deletes a record through delete_assignment_record', async () => {
		const wrapper = mountGS()
		await flushPromises()
		await buttonsByText(wrapper, 'Records')[0].trigger('click')
		await flushPromises()

		await buttonsByText(wrapper, '')[0].trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith('lms.lms.grading.delete_assignment_record', {
			name: 'REC-1',
		})
	})

	it('adds a manual record for the selected assignment type', async () => {
		const wrapper = mountGS()
		await flushPromises()
		await buttonsByText(wrapper, 'Records')[0].trigger('click')
		await flushPromises()

		// The add-record form targets the first configured type by default.
		const titleInput = wrapper.findAll('input.record-input')
		await titleInput[2].setValue('Extra credit')
		await buttonsByText(wrapper, 'Add record')[0].trigger('click')
		await flushPromises()

		const addCall = h.call.mock.calls.find(
			(c) => c[0] === 'lms.lms.grading.save_assignment_record'
		)
		expect(addCall).toBeDefined()
		const record = JSON.parse(addCall![1].record)
		expect(record).toMatchObject({
			assignment_type_title: 'Homework',
			assignment_title: 'Extra credit',
			source: 'Manual',
			submission_status: 'Graded',
			score: 0,
			max_score: 100,
		})
	})
})