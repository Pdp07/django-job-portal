// Reusable hybrid skill picker: supports existing DB autocomplete and custom typed skills
document.addEventListener('DOMContentLoaded', () => {
    const pickers = document.querySelectorAll('[data-skill-picker]');
    if (!pickers.length) return;

    const MAX_SKILLS = 25;
    const MAX_DROPDOWN_ITEMS = 8;
    const MAX_QUICK_PICKS = 8;

    const normalize = (value) => value.trim().replace(/\s+/g, ' ');

    pickers.forEach((picker) => {
        const hiddenInput = picker.querySelector('[data-skill-hidden]');
        const textInput = picker.querySelector('[data-skill-input]');
        const addBtn = picker.querySelector('[data-skill-add]');
        const chipList = picker.querySelector('[data-skill-chips]');
        const emptyHint = picker.querySelector('[data-skill-empty]');
        const suggestionsBox = picker.querySelector('[data-skill-suggestions]');
        const quickPicksBox = picker.querySelector('[data-skill-quick-picks]');
        const quickPicksWrap = picker.querySelector('[data-skill-quick-wrap]');
        const dataScriptId = picker.getAttribute('data-skills-source');

        if (!hiddenInput || !textInput || !chipList || !suggestionsBox) return;

        let availableSkills = [];
        if (dataScriptId) {
            const scriptEl = document.getElementById(dataScriptId);
            if (scriptEl) {
                try {
                    availableSkills = JSON.parse(scriptEl.textContent) || [];
                } catch (err) {
                    availableSkills = [];
                }
            }
        }

        let selectedSkills = [];
        let activeSuggestionIndex = -1;

        // Check if a skill is already added (case-insensitive)
        const hasSkill = (name) => {
            const lower = name.toLowerCase();
            return selectedSkills.some((item) => item.toLowerCase() === lower);
        };

        // Match official casing from DB if the typed skill already exists
        const matchExistingCase = (name) => {
            const lower = name.toLowerCase();
            const found = availableSkills.find((item) => item.toLowerCase() === lower);
            return found || name;
        };

        // Sync hidden form input with selected chips
        const syncHiddenInput = () => {
            hiddenInput.value = selectedSkills.join(', ');
        };

        // Render removable skill chips
        const renderChips = () => {
            chipList.innerHTML = '';

            if (!selectedSkills.length) {
                if (emptyHint) emptyHint.classList.remove('d-none');
            } else {
                if (emptyHint) emptyHint.classList.add('d-none');

                selectedSkills.forEach((skill, index) => {
                    const chip = document.createElement('span');
                    chip.className = 'skill-chip badge badge-teal rounded-pill d-inline-flex align-items-center gap-1';

                    const label = document.createElement('span');
                    label.textContent = skill;

                    const removeBtn = document.createElement('button');
                    removeBtn.type = 'button';
                    removeBtn.className = 'skill-chip-remove';
                    removeBtn.setAttribute('aria-label', `Remove ${skill}`);
                    removeBtn.innerHTML = '<i class="bi bi-x"></i>';
                    removeBtn.addEventListener('click', () => {
                        selectedSkills.splice(index, 1);
                        syncHiddenInput();
                        renderChips();
                        renderQuickPicks();
                        renderSuggestions();
                    });

                    chip.appendChild(label);
                    chip.appendChild(removeBtn);
                    chipList.appendChild(chip);
                });
            }
        };

        // Render up to 8 one-tap popular/existing skills below the input
        const renderQuickPicks = () => {
            if (!quickPicksBox || !quickPicksWrap) return;

            const remaining = availableSkills
                .filter((skill) => !hasSkill(skill))
                .slice(0, MAX_QUICK_PICKS);

            if (!remaining.length) {
                quickPicksWrap.classList.add('d-none');
                return;
            }

            quickPicksWrap.classList.remove('d-none');
            quickPicksBox.innerHTML = '';

            remaining.forEach((skill) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'skill-quick-pill';
                btn.innerHTML = `<i class="bi bi-plus"></i><span></span>`;
                btn.querySelector('span').textContent = skill;
                btn.addEventListener('click', () => {
                    addSkillsFromString(skill);
                    textInput.focus();
                });
                quickPicksBox.appendChild(btn);
            });
        };

        // Hide the autocomplete dropdown
        const hideSuggestions = () => {
            suggestionsBox.classList.add('d-none');
            suggestionsBox.innerHTML = '';
            activeSuggestionIndex = -1;
        };

        // Render filtered autocomplete matches plus a custom add option
        const renderSuggestions = () => {
            const query = normalize(textInput.value);
            suggestionsBox.innerHTML = '';
            activeSuggestionIndex = -1;

            if (!query) {
                hideSuggestions();
                return;
            }

            const queryLower = query.toLowerCase();
            const matches = availableSkills
                .filter((skill) => !hasSkill(skill) && skill.toLowerCase().includes(queryLower))
                .sort((a, b) => {
                    const aStarts = a.toLowerCase().startsWith(queryLower) ? 0 : 1;
                    const bStarts = b.toLowerCase().startsWith(queryLower) ? 0 : 1;
                    return aStarts - bStarts || a.localeCompare(b);
                })
                .slice(0, MAX_DROPDOWN_ITEMS);

            const hasExactAvailable = availableSkills.some((s) => s.toLowerCase() === queryLower);
            const showCustomOption = !hasSkill(query) && !hasExactAvailable;

            if (!matches.length && !showCustomOption) {
                hideSuggestions();
                return;
            }

            matches.forEach((skill) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'skill-suggestion-item';
                btn.textContent = skill;
                btn.addEventListener('click', () => {
                    addSkillsFromString(skill);
                    textInput.value = '';
                    hideSuggestions();
                    textInput.focus();
                });
                suggestionsBox.appendChild(btn);
            });

            if (showCustomOption) {
                const customBtn = document.createElement('button');
                customBtn.type = 'button';
                customBtn.className = 'skill-suggestion-item skill-suggestion-custom';
                customBtn.innerHTML = `<i class="bi bi-plus-circle text-teal me-2"></i>Add "<strong></strong>"`;
                customBtn.querySelector('strong').textContent = query;
                customBtn.addEventListener('click', () => {
                    addSkillsFromString(query);
                    textInput.value = '';
                    hideSuggestions();
                    textInput.focus();
                });
                suggestionsBox.appendChild(customBtn);
            }

            suggestionsBox.classList.remove('d-none');
        };

        // Add one or more comma-separated skills
        const addSkillsFromString = (rawValue) => {
            if (!rawValue) return;
            const parts = rawValue.split(',');
            let changed = false;

            parts.forEach((part) => {
                if (selectedSkills.length >= MAX_SKILLS) return;
                const clean = normalize(part).slice(0, 50);
                if (!clean || hasSkill(clean)) return;
                selectedSkills.push(matchExistingCase(clean));
                changed = true;
            });

            if (changed) {
                syncHiddenInput();
                renderChips();
                renderQuickPicks();
            }
        };

        // Load initial skills from hidden field value
        if (hiddenInput.value) {
            addSkillsFromString(hiddenInput.value);
        } else {
            renderChips();
            renderQuickPicks();
        }

        // Input typing and comma detection
        textInput.addEventListener('input', () => {
            if (textInput.value.includes(',')) {
                addSkillsFromString(textInput.value);
                textInput.value = '';
                hideSuggestions();
                return;
            }
            renderSuggestions();
        });

        // Keyboard navigation and Enter handling without submitting the form
        textInput.addEventListener('keydown', (event) => {
            const items = suggestionsBox.querySelectorAll('.skill-suggestion-item');

            if (event.key === 'ArrowDown' && items.length) {
                event.preventDefault();
                activeSuggestionIndex = (activeSuggestionIndex + 1) % items.length;
                items.forEach((el, idx) => el.classList.toggle('active', idx === activeSuggestionIndex));
                return;
            }

            if (event.key === 'ArrowUp' && items.length) {
                event.preventDefault();
                activeSuggestionIndex = (activeSuggestionIndex - 1 + items.length) % items.length;
                items.forEach((el, idx) => el.classList.toggle('active', idx === activeSuggestionIndex));
                return;
            }

            if (event.key === 'Escape') {
                hideSuggestions();
                return;
            }

            if (event.key === 'Enter') {
                event.preventDefault();
                if (activeSuggestionIndex >= 0 && items[activeSuggestionIndex]) {
                    items[activeSuggestionIndex].click();
                } else if (normalize(textInput.value)) {
                    addSkillsFromString(textInput.value);
                    textInput.value = '';
                    hideSuggestions();
                }
            }
        });

        // Dedicated Add button for touch and mobile keyboards
        if (addBtn) {
            addBtn.addEventListener('click', () => {
                if (!normalize(textInput.value)) {
                    textInput.focus();
                    return;
                }
                addSkillsFromString(textInput.value);
                textInput.value = '';
                hideSuggestions();
                textInput.focus();
            });
        }

        // Close suggestions when clicking outside this picker
        document.addEventListener('click', (event) => {
            if (!picker.contains(event.target)) {
                hideSuggestions();
            }
        });

        // Automatically include any pending typed skill before submitting the form
        const parentForm = picker.closest('form');
        if (parentForm) {
            parentForm.addEventListener('submit', () => {
                if (normalize(textInput.value)) {
                    addSkillsFromString(textInput.value);
                    textInput.value = '';
                }
                syncHiddenInput();
            });
        }
    });
});