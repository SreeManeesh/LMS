<template>
	<TabsRoot
		v-model="activeTab"
		orientation="vertical"
		activation-mode="manual"
		class="flex h-full min-h-0 flex-col bg-surface-base sm:flex-row"
	>
		<h1 class="sr-only">{{ __('Settings') }}</h1>
		<SettingsSidebar>
			<SettingsNavGroup
				v-for="group in tabs"
				:key="group.label"
				:label="group.hideLabel ? undefined : __(group.label)"
			>
				<!-- CRM's sidebar type: xs-medium group headings, sm item labels.
				     Set on inner spans — the library's own text-base sits on the
				     wrapper and would otherwise win the cascade. -->
				<template #label>
					<span class="text-xs-medium text-ink-gray-5">
						{{ __(group.label) }}
					</span>
				</template>
				<SettingsNavItem
					v-for="item in group.items"
					:key="item.label"
					:value="item.label"
				>
					<template #prefix>
						<span :class="[item.icon, 'size-4 shrink-0 text-ink-gray-7']" />
					</template>
					<span class="text-sm text-ink-gray-8">{{ __(item.label) }}</span>
				</SettingsNavItem>
			</SettingsNavGroup>
		</SettingsSidebar>
		<SettingsContent v-if="data.doc">
			<SettingsPanel
				v-for="item in items"
				:key="item.label"
				:value="item.label"
			>
				<component
					v-if="item.template"
					:is="item.template"
					v-bind="panelProps(item)"
				/>
				<SettingDetails
					v-else
					:sections="item.sections"
					:label="item.label"
					:description="item.description"
					:data="data"
				/>
			</SettingsPanel>
		</SettingsContent>
	</TabsRoot>
</template>
<script setup>
import {
	SettingsContent,
	SettingsNavGroup,
	SettingsNavItem,
	SettingsPanel,
	SettingsSidebar,
	createDocumentResource,
} from 'frappe-ui'
import { TabsRoot } from 'reka-ui'
import { computed, ref, watch } from 'vue'
import { useSettings } from '@/stores/settings'
import SettingDetails from '@/components/Settings/SettingDetails.vue'
import { getVisibleSettingsTabs } from '@/utils/settingsTabs'

const doctype = ref('LMS Settings')
const settingsStore = useSettings()
const activeTab = ref(settingsStore.activeTab || '')

const data = createDocumentResource({
	doctype: doctype.value,
	name: doctype.value,
	fields: ['*'],
	cache: doctype.value,
	auto: true,
})

const tabs = computed(() => getVisibleSettingsTabs(settingsStore))

const items = computed(() => tabs.value.flatMap((group) => group.items))

watch(items, (value) => {
	if (!activeTab.value && value.length) {
		activeTab.value = value[0].label
	}
})
watch(activeTab, (value) => {
	if (value) settingsStore.activeTab = value
})

// Members and Transactions navigate on their own from inside the page; `show`
// tells them they are already open (their modal widgets would otherwise want
// to hide a parent dialog that no longer exists).
const panelProps = (item) => ({
	label: item.label,
	description: item.description,
	...(['Users', 'Transactions'].includes(item.label) ? { show: true } : {}),
})
</script>