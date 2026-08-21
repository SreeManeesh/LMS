<template>
	<SettingsLayout :title="label" :description="__(description)">
		<div class="grid grid-cols-3 gap-2 max-w-xl">
			<a
				v-for="app in apps.data"
				:key="app.name"
				:href="app.route"
				class="flex flex-col gap-1.5 rounded justify-center items-center py-2 px-3 hover:bg-surface-gray-2"
			>
				<img class="size-8" :src="app.logo" />
				<div class="text-sm text-ink-gray-7">{{ app.title }}</div>
			</a>
		</div>
	</SettingsLayout>
</template>
<script setup>
import { createResource } from 'frappe-ui'
import SettingsLayout from '@/components/Layouts/SettingsLayout.vue'

defineProps({
	label: {
		type: String,
		required: true,
	},
	description: {
		type: String,
		default: '',
	},
})

const apps = createResource({
	url: 'frappe.apps.get_apps',
	cache: 'apps',
	auto: true,
	transform: (data) => {
		let _apps = [
			{
				name: 'frappe',
				logo: '/assets/lms/images/desk.png',
				title: __('Desk'),
				route: '/desk/learning',
			},
		]
		data.map((app) => {
			if (app.name === 'lms') return
			_apps.push({
				name: app.name,
				logo: app.logo,
				title: __(app.title),
				route: app.route,
			})
		})
		return _apps
	},
})
</script>