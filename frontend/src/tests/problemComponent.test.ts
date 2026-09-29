/**
 * ProblemBlock.vue — the in-lesson problem component renderer.
 *
 * Covers every interactive answer type (single choice, multiple select,
 * numeric, math, drag-and-drop, image map, manual types), the payload shapes
 * lms.lms.grading.submit_problem expects, the attempts/hints loop, and
 * get_problem_state restore. Assertions on the answer payload are the contract
 * with the backend: choices = JSON-quoted string, MS = JSON array, DnD = JSON
 * object {item_id: group_id}, Image Map = JSON {"region": id}, Numeric = raw.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ProblemBlock from '@/components/ProblemBlock.vue'

const h = vi.hoisted(() => ({
	call: vi.fn(),
	problemOnSuccess: null as null | ((data: unknown) => void),
	stateOnSuccess: null as null | ((data: unknown) => void),
}))

vi.mock('frappe-ui', () => ({
	Badge: { template: '<span class="badge-stub"><slot /></span>' },
	Button: {
		template:
			'<button type="button" :disabled="disabled" class="btn-stub"><slot /></button>',
	},
	createResource: (opts: { url: string; onSuccess?: (d: unknown) => void }) => {
		if (opts.url === 'lms.lms.grading.get_problem') {
			h.problemOnSuccess = opts.onSuccess ?? null
			return { data: null, loading: false, fetch: vi.fn(), reload: vi.fn() }
		}
		if (opts.url === 'lms.lms.grading.get_problem_state') {
			h.stateOnSuccess = opts.onSuccess ?? null
			return { data: null, loading: false, fetch: vi.fn(), reload: vi.fn() }
		}
		return { data: null, loading: false, fetch: vi.fn(), reload: vi.fn() }
	},
	call: h.call,
}))

vi.mock('@/utils/sanitizeRichHTML', () => ({
	sanitizeRichHTML: (value: string | null) => value ?? '',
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

const CHOICES_PAYLOAD = {
	name: 'Q1',
	question: '<p>What is Python?</p>',
	type: 'Choices',
	marks: 2,
	max_attempts: 0,
	hints_total: 2,
	options: [
		{ field: 'option_1', text: 'Python' },
		{ field: 'option_2', text: 'Java' },
	],
}

const CORRECT_RESULT = {
	correct: true,
	score: 2,
	max_score: 2,
	needs_manual_grading: false,
	hint: null,
	feedback: null,
	attempts_used: 1,
	attempts_left: -1,
	hints_used: 0,
	hints_total: 2,
	status: 'Correct',
}

const mountBlock = (question = 'QTS-2026-00091') =>
	mount(ProblemBlock, {
		props: {
			course: 'course-data-privacy',
			lesson: 'LESSON-1',
			question,
		},
		global: {
			// `__` is a frappe globalProperty in the app (see mountComponent) —
			// templates resolve it through the render context proxy.
			mocks: { __: (s: string) => s },
		},
	})

describe('ProblemBlock', () => {
	beforeEach(() => {
		h.call.mockReset()
		h.problemOnSuccess = null
		h.stateOnSuccess = null
	})

	it('renders the question and options for a single-choice problem', async () => {
		const wrapper = mountBlock()
		h.problemOnSuccess?.(CHOICES_PAYLOAD)
		await flushPromises()

		expect(wrapper.text()).toContain('What is Python?')
		expect(
			wrapper.findAll('[data-testid="problem-options"] input[type="radio"]')
		).toHaveLength(2)
		expect(wrapper.text()).toContain('2 pts')
	})

	it('submits a single choice as a JSON-quoted string', async () => {
		h.call.mockResolvedValueOnce(CORRECT_RESULT)
		const wrapper = mountBlock()
		h.problemOnSuccess?.(CHOICES_PAYLOAD)
		await flushPromises()

		const radios = wrapper.findAll('input[type="radio"]')
		await radios[0].setValue()
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith(
			'lms.lms.grading.submit_problem',
			expect.objectContaining({
				course: 'course-data-privacy',
				lesson: 'LESSON-1',
				question: 'QTS-2026-00091',
				question_type: 'Choices',
				answer: JSON.stringify('Python'),
			})
		)
		expect(wrapper.find('[data-testid="problem-result"]').text()).toContain('Correct')
		expect(wrapper.text()).toContain('Solved')
	})

	it('submits a Multiple Select answer as a JSON array', async () => {
		h.call.mockResolvedValueOnce(CORRECT_RESULT)
		const wrapper = mountBlock()
		h.problemOnSuccess?.({
			...CHOICES_PAYLOAD,
			type: 'Multiple Select',
			question: 'Pick the languages',
			options: [
				{ field: 'option_1', text: 'A' },
				{ field: 'option_2', text: 'B' },
				{ field: 'option_3', text: 'C' },
			],
		})
		await flushPromises()

		const checkboxes = wrapper.findAll('input[type="checkbox"]')
		await checkboxes[0].setValue(true)
		await checkboxes[2].setValue(true)
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith(
			'lms.lms.grading.submit_problem',
			expect.objectContaining({
				question_type: 'Multiple Select',
				answer: JSON.stringify(['A', 'C']),
			})
		)
	})

	it('sends a Numeric Input value as-is', async () => {
		h.call.mockResolvedValueOnce({ ...CORRECT_RESULT, score: 1, max_score: 1 })
		const wrapper = mountBlock()
		h.problemOnSuccess?.({
			name: 'Q3',
			question: '<p>5 x 10?</p>',
			type: 'Numeric Input',
			marks: 1,
			max_attempts: 0,
			hints_total: 0,
			tolerance: 0,
		})
		await flushPromises()

		await wrapper.find('input[type="number"]').setValue(50)
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith(
			'lms.lms.grading.submit_problem',
			expect.objectContaining({
				question_type: 'Numeric Input',
				answer: 50,
			})
		)
	})

	it('sends a Math Expression Input answer as a JSON-quoted string', async () => {
		h.call.mockResolvedValueOnce({ ...CORRECT_RESULT, score: 1, max_score: 1 })
		const wrapper = mountBlock()
		h.problemOnSuccess?.({
			name: 'Q4',
			question: '<p>50 * 2?</p>',
			type: 'Math Expression Input',
			marks: 1,
			max_attempts: 0,
			hints_total: 0,
			tolerance: 0.001,
		})
		await flushPromises()

		await wrapper.find('input[type="text"]').setValue('50*2')
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith(
			'lms.lms.grading.submit_problem',
			expect.objectContaining({
				question_type: 'Math Expression Input',
				answer: JSON.stringify('50*2'),
			})
		)
	})

	it('places items into groups and submits a Drag and Drop mapping', async () => {
		h.call.mockResolvedValueOnce({ ...CORRECT_RESULT, score: 1, max_score: 1 })
		const wrapper = mountBlock()
		h.problemOnSuccess?.({
			name: 'Q5',
			question: '<p>Sort the items</p>',
			type: 'Drag and Drop',
			marks: 1,
			max_attempts: 0,
			hints_total: 0,
			groups: [
				{ id: 'lang', title: 'Languages' },
				{ id: 'web', title: 'Web' },
			],
			items: [
				{ id: 'python', label: 'Python' },
				{ id: 'html', label: 'HTML' },
			],
		})
		await flushPromises()

		// Select the "Languages" group, then click the "Python" pool item.
		const groups = wrapper.findAll('[role="button"]')
		await groups[0].trigger('click')
		const poolButton = wrapper
			.findAll('button')
			.find((b) => b.text() === 'Python')!
		await poolButton.trigger('click')

		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith(
			'lms.lms.grading.submit_problem',
			expect.objectContaining({
				question_type: 'Drag and Drop',
				answer: JSON.stringify({ python: 'lang' }),
			})
		)
	})

	it('selects a region and submits an Image Mapped Input answer', async () => {
		h.call.mockResolvedValueOnce({ ...CORRECT_RESULT, score: 1, max_score: 1 })
		const wrapper = mountBlock()
		h.problemOnSuccess?.({
			name: 'Q6',
			question: '<p>Click the right region</p>',
			type: 'Image Mapped Input',
			marks: 1,
			max_attempts: 0,
			hints_total: 0,
			image: '/files/map.png',
			regions: [{ id: 'r1', x: 10, y: 10, w: 20, h: 20 }],
		})
		await flushPromises()

		expect(wrapper.find('img').attributes('src')).toBe('/files/map.png')
		await wrapper.find('[data-testid="problem-imagemap"] .absolute').trigger('click')
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith(
			'lms.lms.grading.submit_problem',
			expect.objectContaining({
				question_type: 'Image Mapped Input',
				answer: JSON.stringify({ region: 'r1' }),
			})
		)
	})

	it('shows a hint after a wrong attempt and then the final feedback', async () => {
		h.call
			.mockResolvedValueOnce({
				correct: false,
				score: 0,
				max_score: 2,
				needs_manual_grading: false,
				hint: 'Think about programming languages',
				feedback: null,
				attempts_used: 1,
				attempts_left: 1,
				hints_used: 1,
				hints_total: 2,
				status: 'Wrong',
			})
			.mockResolvedValueOnce({
				...CORRECT_RESULT,
				attempts_used: 2,
				feedback: 'Nice work!',
			})
		const wrapper = mountBlock()
		h.problemOnSuccess?.(CHOICES_PAYLOAD)
		await flushPromises()

		const radios = wrapper.findAll('input[type="radio"]')
		await radios[1].setValue()
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()
		expect(wrapper.find('[data-testid="problem-result"]').text()).toContain(
			'Think about programming languages'
		)

		await radios[0].setValue()
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()
		expect(wrapper.find('[data-testid="problem-result"]').text()).toContain(
			'Nice work!'
		)
	})

	it('restores prior state and blocks further attempts at the cap', async () => {
		h.call.mockResolvedValueOnce(CORRECT_RESULT)
		const wrapper = mountBlock()
		h.problemOnSuccess?.({ ...CHOICES_PAYLOAD, max_attempts: 2 })
		await flushPromises()

		h.stateOnSuccess?.({
			attempts: 2,
			hints_used: 2,
			status: 'Failed',
			is_correct: false,
			score: 0,
			max_score: 2,
			feedback: null,
		})
		await flushPromises()

		// The failed state restores the attempt counter (no result is shown
		// for a failed restore), the button is locked, and the remaining count
		// reads zero.
		expect(wrapper.text()).toContain('Attempts used: 2')
		expect(wrapper.text()).toContain('0 left')
		expect(wrapper.find('button.btn-stub').attributes('disabled')).toBeDefined()
		// Re-answering a fresh problem at the cap is also blocked.
		await wrapper.findAll('input[type="radio"]')[0].setValue()
		expect(wrapper.find('button.btn-stub').attributes('disabled')).toBeDefined()
	})

	it('restores a Solved state after a refresh', async () => {
		const wrapper = mountBlock()
		h.problemOnSuccess?.(CHOICES_PAYLOAD)
		await flushPromises()

		h.stateOnSuccess?.({
			attempts: 1,
			hints_used: 0,
			status: 'Correct',
			is_correct: true,
			score: 2,
			max_score: 2,
			feedback: null,
		})
		await flushPromises()

		expect(wrapper.find('[data-testid="problem-result"]').text()).toContain('Correct!')
		expect(wrapper.find('button.btn-stub').attributes('disabled')).toBeDefined()
	})

	it('renders a manual-graded type and flags it for the instructor', async () => {
		h.call.mockResolvedValueOnce({
			correct: false,
			score: 0,
			max_score: 5,
			needs_manual_grading: true,
			reason: 'Requires an instructor',
			hint: null,
			feedback: null,
			attempts_used: 1,
			attempts_left: -1,
			hints_used: 0,
			hints_total: 0,
			status: 'Needs Manual Grading',
		})
		const wrapper = mountBlock()
		h.problemOnSuccess?.({
			name: 'Q7',
			question: '<p>Explain why</p>',
			type: 'Open Ended',
			marks: 5,
			max_attempts: 0,
			hints_total: 0,
		})
		await flushPromises()

		expect(wrapper.find('[data-testid="problem-manual"] textarea')).toBeTruthy()
		await wrapper.find('textarea').setValue('Because reasons')
		await wrapper.find('button.btn-stub').trigger('click')
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith(
			'lms.lms.grading.submit_problem',
			expect.objectContaining({
				question_type: 'Open Ended',
				answer: JSON.stringify('Because reasons'),
			})
		)
		expect(wrapper.find('[data-testid="problem-result"]').text()).toContain(
			'awaiting manual grading'
		)
		expect(wrapper.find('button.btn-stub').attributes('disabled')).toBeDefined()
	})

	it('renders nothing until the problem data arrives', async () => {
		const wrapper = mountBlock()
		// The mocked resources never auto-fetch, so no detail is set yet.
		expect(wrapper.text()).toBe('')
	})
})