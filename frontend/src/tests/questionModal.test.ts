/**
 * Question.vue — the lesson quiz question authoring modal.
 *
 * Guards the extended authoring surface: all 14 problem types selectable, the
 * "Problem settings" section (max attempts, hints, final feedback, per-type
 * JSON config + image upload), and type-dependent guidance. The question is
 * created with a doc payload that includes the new fields.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import Question from '@/components/Modals/Question.vue'

const h = vi.hoisted(() => ({
	createResource: vi.fn(),
	toast: { success: vi.fn(), error: vi.fn() },
}))

vi.mock('frappe-ui', () => ({
	Dialog: {
		props: ['open'],
		emits: ['update:open'],
		template: '<div class="dialog-stub" v-if="open"><slot /></div>',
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
	Button: { template: '<button type="button" class="btn-stub"><slot /></button>' },
	FileUploader: {
		template: '<div class="file-uploader-stub" />',
	},
	toast: h.toast,
	createResource: h.createResource,
}))

vi.mock('frappe-ui/frappe', () => ({
	useOnboarding: () => ({ updateOnboardingStep: vi.fn() }),
}))

vi.mock('@/components/RichTextEditor.vue', () => ({
	default: { template: '<div class="rte-stub" />' },
}))
vi.mock('@/components/Controls/Link.vue', () => ({
	default: { template: '<div class="link-stub" />' },
}))
vi.mock('@/components/Controls/BooleanSwitch.vue', () => ({
	default: {
		props: ['modelValue'],
		emits: ['update:modelValue'],
		template:
			'<input type="checkbox" :checked="modelValue" @change="$emit(\'update:modelValue\', $event.target.checked)" />',
	},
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

const ALL_TYPES = [
	'Choices',
	'Dropdown',
	'Multiple Select',
	'User Input',
	'Text Input',
	'Numeric Input',
	'Open Ended',
	'Drag and Drop',
	'Image Mapped Input',
	'Math Expression Input',
	'Staff Graded Points',
	'Custom JavaScript',
	'Custom Python',
	'Circuit Schematic Builder',
]

// Every frappe.client.insert doc built by makeParams, in order.
const capturedInsertDocs: { doc: Record<string, unknown> }[] = []

const makeResource = (opts?: {
	url?: string
	makeParams?: (values: unknown) => { doc: Record<string, unknown> }
	onSuccess?: (d: unknown) => void
}) => ({
	fetch: opts?.onSuccess ?? vi.fn(),
	submit: (
		values: unknown,
		handlers?: { onSuccess?: (d: unknown) => void; onError?: (e: unknown) => void }
	) => {
		if (opts?.makeParams) capturedInsertDocs.push(opts.makeParams(values))
		handlers?.onSuccess?.({ name: 'Q-INSERTED' })
	},
	data: null,
})

const mountModal = (questionDetail = { question: '', marks: 1 }) => {
	capturedInsertDocs.length = 0
	h.createResource.mockImplementation((opts?: {
		url?: string
		makeParams?: (values: unknown) => { doc: Record<string, unknown> }
		onSuccess?: (d: unknown) => void
	}) => makeResource(opts))
	const wrapper = mount(Question, {
		props: {
			modelValue: true,
			questionDetail,
			// defineModel('quiz') reads the plain `quiz` prop — quiz.value is
			// the object itself.
			quiz: { doc: { name: 'QUIZ-1' }, reload: vi.fn() },
		},
		global: {
			provide: {
				$user: { data: { name: 'a@b.c', is_system_manager: true } },
				$socket: { on: vi.fn(), off: vi.fn() },
				$dialog: { open: vi.fn() },
			},
			mocks: { __: (s: string) => s },
		},
	})
	return wrapper
}

describe('Question authoring modal', () => {
	beforeEach(() => {
		h.createResource.mockReset()
		h.toast.success.mockReset()
		h.toast.error.mockReset()
	})

	it('offers all 14 problem types', async () => {
		const wrapper = mountModal()
		await flushPromises()

		const typeSelect = wrapper.find('[data-label="Type"] select')
		const labels = typeSelect.findAll('option').map((o) => o.text())
		expect(labels).toEqual(ALL_TYPES)
	})

	it('shows Problem settings with attempts, hints and final feedback by default', async () => {
		const wrapper = mountModal()
		await flushPromises()

		expect(wrapper.text()).toContain('Problem settings')
		expect(wrapper.find('[data-label="Max attempts"] input')).toBeTruthy()
		expect(wrapper.find('[data-label="Hints (one per line)"] textarea')).toBeTruthy()
		expect(wrapper.find('[data-label="Final feedback"] textarea')).toBeTruthy()
	})

	it('switching to Drag and Drop shows the JSON config with a mapping placeholder', async () => {
		const wrapper = mountModal()
		await flushPromises()

		const typeSelect = wrapper.find('[data-label="Type"] select')
		await typeSelect.setValue('Drag and Drop')
		await flushPromises()

		const configArea = wrapper.find('textarea[rows="5"]')
		expect(configArea.exists()).toBe(true)
		expect(configArea.attributes('placeholder') ?? '').toContain('"mapping"')
		expect(wrapper.text()).toContain('groups and items are shown to students')
	})

	it('switching to Image Mapped Input adds the image uploader and config help', async () => {
		const wrapper = mountModal()
		await flushPromises()

		const typeSelect = wrapper.find('[data-label="Type"] select')
		await typeSelect.setValue('Image Mapped Input')
		await flushPromises()

		expect(wrapper.find('.file-uploader-stub').exists()).toBe(true)
		const configArea = wrapper.find('textarea[rows="5"]')
		expect(configArea.attributes('placeholder') ?? '').toContain('"correct_region"')
		expect(wrapper.text()).toContain('regions use % coordinates')
	})

	it('switching to Math Expression Input shows the accepted-expression help', async () => {
		const wrapper = mountModal()
		await flushPromises()

		const typeSelect = wrapper.find('[data-label="Type"] select')
		await typeSelect.setValue('Math Expression Input')
		await flushPromises()

		expect(wrapper.text()).toContain('sqrt/abs/floor/ceil')
	})

	it('notes manual grading for staff-graded types (never executed or auto-scored)', async () => {
		const wrapper = mountModal()
		await flushPromises()

		const typeSelect = wrapper.find('[data-label="Type"] select')
		await typeSelect.setValue('Custom JavaScript')
		await flushPromises()

		expect(wrapper.text()).toContain('graded manually by an instructor')
		expect(wrapper.text()).not.toContain('sqrt/abs/floor/ceil')
	})

	it('creates the question with the new problem fields in the insert payload', async () => {
		const wrapper = mountModal()
		await flushPromises()

		// Fill the problem-settings hints and save.
		const hintsArea = wrapper.find('[data-label="Hints (one per line)"] textarea')
		await hintsArea.setValue('Europe\nFrance')
		const saveButton = wrapper
			.findAll('button.btn-stub')
			.find((b) => b.text().trim() === 'Save')!
		await saveButton.trigger('click')
		await flushPromises()

		const questionDoc = capturedInsertDocs
			.map((p) => p.doc)
			.find((d) => d.doctype === 'LMS Question')
		expect(questionDoc).toBeDefined()
		expect(questionDoc!.hints).toBe('Europe\nFrance')
		expect(questionDoc!.max_attempts).toBe(0)
		expect(typeof questionDoc!.final_feedback).toBe('string')
		expect(h.toast.success).toHaveBeenCalled()
	})
})