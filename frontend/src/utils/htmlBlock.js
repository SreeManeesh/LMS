// htmlBlock.js
// EditorJS tool: an HTML component block.
//
// Instructor authors raw HTML in the editor. On save (and on any render) the
// payload passes through DOMPurify (see sanitizeEditorJs), and the read-only
// render additionally sanitizes — scripts, iframes, style blocks and on*
// handlers are stripped, so untrusted HTML can never execute. Instructors who
// need a video/iframe should use the Video/Embed block instead.
import DOMPurify from 'dompurify'

const toolboxIcon = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>`

export class HtmlBlock {
	constructor({ data, readOnly }) {
		this.data = data || {}
		this.readOnly = Boolean(readOnly)
	}

	static get toolbox() {
		return {
			title: __('HTML'),
			icon: toolboxIcon,
		}
	}

	static get isReadOnlySupported() {
		return true
	}

	render() {
		const wrapper = document.createElement('div')
		wrapper.dataset.testid = 'html-block'
		if (this.readOnly) {
			// Data was already sanitized by sanitizeEditorJs; a second pass is
			// cheap defense-in-depth for any other render path.
			const html = DOMPurify.sanitize(this.data.html || '', {
				FORBID_TAGS: ['style', 'link', 'meta', 'base'],
			})
			wrapper.className = 'html-component rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4'
			wrapper.innerHTML = `
				<div class="mb-2 flex items-center gap-1.5 text-p-sm font-medium text-ink-gray-5">
					<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide-code"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
					<span>${__('HTML component')}</span>
				</div>
				<div class="html-component-body prose prose-sm max-w-none !whitespace-normal">${html}</div>
			`
		} else {
			wrapper.className = 'html-component-editor rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4'
			const textarea = document.createElement('textarea')
			textarea.className =
				'block w-full resize-y rounded-md border border-outline-gray-2 bg-surface-base p-3 font-mono text-p-sm text-ink-gray-8 focus:border-outline-gray-3 focus:outline-none min-h-[8rem]'
			textarea.placeholder = __('Paste HTML here… (scripts & iframes are removed for safety)')
			textarea.value = this.data.html || ''
			textarea.addEventListener('input', (e) => {
				this.data.html = e.target.value
			})
			wrapper.innerHTML = `
				<div class="mb-2 flex items-center gap-1.5 text-p-sm font-medium text-ink-gray-5">
					<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide-code"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
					<span>${__('HTML component')}</span>
				</div>
			`
			wrapper.appendChild(textarea)
		}
		this.wrapper = wrapper
		return wrapper
	}

	save() {
		return { html: this.data.html || '' }
	}
}