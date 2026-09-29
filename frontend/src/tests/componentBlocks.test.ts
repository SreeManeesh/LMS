/**
 * EditorJS course-component blocks (html / discussion / problem).
 *
 * 1. getEditorTools registers the three new tools and threads the lesson
 *    context (course/lesson/doctype/docname) through tool config — that is what
 *    lets the read-only lesson renderer mount live Discussions/ProblemBlock
 *    instances.
 * 2. sanitizeEditorJs strips script/iframe/style/on* from the HTML component
 *    payload (and leaves every other block untouched).
 * 3. Each tool round-trips its editor data through render()/save() and mounts
 *    its Vue component in read-only mode with the right props.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'

const h = vi.hoisted(() => ({
	call: vi.fn(),
	mountComponent: vi.fn(),
}))

vi.mock('frappe-ui', () => ({
	call: h.call,
	toast: { success: vi.fn(), error: vi.fn() },
	createResource: vi.fn(() => ({
		data: null,
		loading: false,
		fetch: vi.fn(),
		submit: vi.fn(),
		reload: vi.fn(),
	})),
	Dialog: { template: '<div><slot /></div>' },
	Button: { template: '<button><slot /></button>' },
}))
// Discussions.vue (lazy-loaded by the discussion tool) transitively imports
// frappe-ui/frappe whose ESM layout breaks under vitest — stub it out.
vi.mock('frappe-ui/frappe', () => ({
	useOnboarding: () => ({ updateOnboardingStep: vi.fn() }),
	useTelemetry: () => ({ trackEvent: vi.fn() }),
	telemetryPlugin: { install: () => {} },
}))
// Something in the '@/utils' toolbox graph pulls plyr, whose UMD bundle reads
// window.matchMedia at import time — same stub used by plyr.test.ts.
vi.mock('plyr', () => ({
	default: class PlyrStub {
		constructor() {}
		destroy() {}
	},
}))
vi.mock('plyr/dist/plyr.css', () => ({}))
vi.mock('vue-router', () => ({
	useRouter: () => ({ push: vi.fn(), replace: vi.fn(), currentRoute: { value: {} } }),
}))
vi.mock('@/utils/mountComponent', () => ({ mountComponent: h.mountComponent }))
vi.mock('@/utils/quiz', () => ({ Quiz: class {} }))
vi.mock('@/utils/program', () => ({ Program: class {} }))
vi.mock('@/utils/assignment', () => ({ Assignment: class {} }))
vi.mock('@/utils/upload', () => ({ Upload: class {} }))
vi.mock('@/utils/markdownParser', () => ({ Markdown: class {} }))
vi.mock('@/utils/code', () => ({ CodeBox: class {} }))
vi.mock('@/stores/settings', () => ({ useSettings: () => ({}) }))
vi.mock('@/stores/user', () => ({
	usersStore: () => ({ userResource: { data: null }, allUsers: {} }),
}))

import { getEditorTools, sanitizeEditorJs } from '@/utils'
import { HtmlBlock } from '@/utils/htmlBlock'
import { DiscussionBlock } from '@/utils/discussionBlock'
import { ProblemTool } from '@/utils/problemBlock'
import Discussions from '@/components/Discussions.vue'
import ProblemBlock from '@/components/ProblemBlock.vue'

vi.stubGlobal('__', (s: string) => s)
window.matchMedia ??= (() => ({
	matches: false,
	addEventListener: () => {},
	removeEventListener: () => {},
})) as unknown as typeof window.matchMedia

// A minimal EditorJS tool api for tools that store this.api.
const fakeApi = { blocks: {}, caret: {}, save: vi.fn() } as unknown as Record<
	string,
	unknown
>

const makeTool = (Tool: new (cfg: Record<string, unknown>) => { render: () => HTMLElement; save: () => Record<string, unknown> }, data: object, readOnly: boolean, config: object = {}) =>
	new Tool({ data, readOnly, config, api: fakeApi })

describe('getEditorTools registration', () => {
	it('registers html, discussion and problem tools', () => {
		const tools = getEditorTools(
			false,
			{},
			{ course: 'C', lesson: 'L', doctype: 'Course Lesson', docname: 'L1' }
		)
		expect(Object.keys(tools)).toEqual(
			expect.arrayContaining(['html', 'discussion', 'problem'])
		)
		// The lesson context travels via tool config so the read-only renderer
		// can mount live discussion/problem components for that lesson.
		expect(tools.discussion.config).toEqual({ doctype: 'Course Lesson', docname: 'L1' })
		expect(tools.problem.config).toEqual({ course: 'C', lesson: 'L' })
	})
})

describe('sanitizeEditorJs (component payload sanitization)', () => {
	it('strips script, iframe, style and on-handlers from the html block', () => {
		const clean = sanitizeEditorJs({
			blocks: [
				{
					type: 'html',
					data: {
						html: '<p onclick="evil()">Hi</p><script>alert(1)</script><iframe src="x"></iframe><style>*{display:none}</style><img onerror="pwn()" src="a.png" />',
					},
				},
				{ type: 'problem', data: { question: 'QTS-2026-00091' } },
				{ type: 'discussion', data: { title: 'Talk' } },
				{ type: 'paragraph', data: { text: '<b>plain</b>' } },
			],
		})
		const htmlData = clean.blocks[0].data.html
		expect(htmlData).not.toContain('<script')
		expect(htmlData).not.toContain('<iframe')
		expect(htmlData).not.toContain('<style')
		expect(htmlData).not.toContain('onclick')
		expect(htmlData).not.toContain('onerror')
		expect(htmlData).toContain('<p>Hi</p>')

		// Non-HTML blocks keep their data untouched.
		expect(clean.blocks[1].data).toEqual({ question: 'QTS-2026-00091' })
		expect(clean.blocks[2].data).toEqual({ title: 'Talk' })
		expect(clean.blocks[3].data.text).toBe('<b>plain</b>')
	})
})

describe('HtmlBlock', () => {
	it('renders a textarea in the editor and saves the raw html', async () => {
		const tool = makeTool(HtmlBlock, { html: '<p>Hello</p>' }, false)
		document.body.appendChild(tool.render())
		const textarea = document.querySelector('textarea')!
		expect(textarea.value).toBe('<p>Hello</p>')

		textarea.value = '<strong>new</strong>'
		textarea.dispatchEvent(new Event('input'))
		expect(tool.save()).toEqual({ html: '<strong>new</strong>' })
		document.body.innerHTML = ''
	})

	it('renders sanitized html read-only (script/iframe stripped)', () => {
		const tool = makeTool(
			HtmlBlock,
			{ html: '<p>Safe</p><script>alert(1)</script><iframe src="x"></iframe><button onclick="evil()">Go</button>' },
			true
		)
		document.body.appendChild(tool.render())
		const body = document.querySelector('.html-component-body')!
		expect(body.innerHTML).toContain('<p>Safe</p>')
		expect(body.innerHTML).not.toContain('<script')
		expect(body.innerHTML).not.toContain('<iframe')
		expect(body.innerHTML).not.toContain('onclick')
		document.body.innerHTML = ''
	})
})

describe('DiscussionBlock', () => {
	beforeEach(() => {
		h.mountComponent.mockReset()
	})

	it('edits the title and saves it', () => {
		const tool = makeTool(DiscussionBlock, { title: 'Top secret' }, false)
		document.body.appendChild(tool.render())
		const input = document.querySelector('input')!
		expect(input.value).toBe('Top secret')

		input.value = 'Renamed'
		input.dispatchEvent(new Event('input'))
		expect(tool.save()).toEqual({ title: 'Renamed' })
		document.body.innerHTML = ''
	})

	it('mounts the shared Discussions component read-only with lesson context', async () => {
		const tool = makeTool(
			DiscussionBlock,
			{ title: 'Ask away' },
			true,
			{ doctype: 'Course Lesson', docname: 'L1' }
		)
		document.body.appendChild(tool.render())
		await flushPromises()

		expect(h.mountComponent).toHaveBeenCalledTimes(1)
		const [component, props, _el] = h.mountComponent.mock.calls[0]
		expect(component).toBe(Discussions)
		expect(props).toMatchObject({
			title: 'Ask away',
			doctype: 'Course Lesson',
			docname: 'L1',
		})
		document.body.innerHTML = ''
	})

	it('shows a fallback when no docname is available', () => {
		const tool = makeTool(DiscussionBlock, { title: 'No context' }, true)
		const el = tool.render()
		document.body.appendChild(el)
		expect(h.mountComponent).not.toHaveBeenCalled()
		expect(el.textContent ?? '').toContain('No context')
		document.body.innerHTML = ''
	})
})

describe('ProblemTool', () => {
	beforeEach(() => {
		h.mountComponent.mockReset()
		h.call.mockReset()
	})

	it('loads the question list into the editor select', async () => {
		h.call.mockResolvedValueOnce([
			{ name: 'QTS-1', type: 'Choices', question: 'What?' },
			{ name: 'QTS-2', type: 'Drag and Drop', question: 'Sort' },
		])
		const tool = makeTool(ProblemTool, { question: 'QTS-1' }, false)
		document.body.appendChild(tool.render())
		await flushPromises()

		expect(h.call).toHaveBeenCalledWith('frappe.client.get_list', {
			doctype: 'LMS Question',
			fields: ['name', 'question', 'type'],
			order_by: 'modified desc',
			limit_page_length: 300,
		})
		const options = Array.from(document.querySelectorAll('select option')).map(
			(o) => o.value
		)
		expect(options).toContain('QTS-1')
		expect(options).toContain('QTS-2')
		document.body.innerHTML = ''
	})

	it('saves the picked question', async () => {
		h.call.mockResolvedValueOnce([])
		const tool = makeTool(ProblemTool, { question: 'QTS-9' }, false)
		document.body.appendChild(tool.render())
		await flushPromises()
		expect(tool.save()).toEqual({ question: 'QTS-9' })
		document.body.innerHTML = ''
	})

	it('mounts ProblemBlock read-only with course/lesson context', () => {
		const tool = makeTool(
			ProblemTool,
			{ question: 'QTS-2026-00091' },
			true,
			{ course: 'C', lesson: 'L' }
		)
		document.body.appendChild(tool.render())

		expect(h.mountComponent).toHaveBeenCalledTimes(1)
		const [component, props, _el] = h.mountComponent.mock.calls[0]
		expect(component).toBe(ProblemBlock)
		expect(props).toEqual({ course: 'C', lesson: 'L', question: 'QTS-2026-00091' })
		document.body.innerHTML = ''
	})

	it('shows a placeholder when no question is selected read-only', () => {
		const tool = makeTool(ProblemTool, {}, true)
		const el = tool.render()
		document.body.appendChild(el)
		expect(h.mountComponent).not.toHaveBeenCalled()
		expect(el.textContent ?? '').toContain('no question selected')
		document.body.innerHTML = ''
	})
})