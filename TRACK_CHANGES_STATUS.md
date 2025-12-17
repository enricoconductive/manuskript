# Track Changes Feature - Status & Testing Guide

**Date**: 2025-12-16
**Status**: Core functionality implemented, needs testing and polish

---

## ✅ Completed Features

### Phase 1-3: Core Infrastructure ✅
- [x] Data structures (TrackedChange, TrackedComment, TrackChangesManager)
- [x] Settings system integration
- [x] Right-side panel UI with collapsible sections
- [x] Panel registration in mainWindow
- [x] Character-level change tracking
- [x] Real-time change capture (insertions/deletions)

### Phase 4: Visual Feedback ⚠️
- [x] Created trackChangesHighlighter.py (NOT YET INTEGRATED)
- [ ] Inline visual markup in editor (green underlines, red markers)
- Note: Currently using panel-only display

### Phase 5: Persistence ✅
- [x] Save track changes to trackchanges.xml
- [x] Load track changes on project open
- [x] Save/restore enabled state

### Recent Improvements ✅
- [x] Proper deletion text capture (stores actual deleted text)
- [x] Accept/Reject functionality
- [x] "Reject All" button to clear changes in bulk
- [x] Visual feedback for toggle (popup + panel title)
- [x] Position recalculation after accept/reject

---

## 🐛 Known Issues to Test/Fix

### Issue #1: Track Changes Toggle
**Symptom**: Changes may still be tracked when "Enable Track Changes" is unchecked

**What to test**:
1. Uncheck "Enable Track Changes"
2. Type text
3. Check if new changes appear in the panel (they shouldn't!)
4. Look for popup confirmation when toggling

**Expected behavior**: When unchecked, no new changes should be created

**Debug info**: Check logs at `~/Library/Application Support/manuskript/manuskript/logs/` for "TOGGLE:" messages

---

### Issue #2: Old Changes from Previous Sessions
**Symptom**: Changes from old sessions showing `<deleted text>` placeholders

**Solution**:
1. Click **"Reject All"** button in Track Changes panel
2. Confirm to clear all old changes
3. Save the project

**Note**: These are persisted changes from before deletion capture was fixed

---

### Issue #3: Deletion Text Capture
**Status**: Fixed but needs testing

**What to test**:
1. Enable Track Changes
2. Type "Photography is what we do"
3. Delete the word "what"
4. Check Track Changes panel - should show "what" (not `<deleted text>`)
5. Click "Reject" - word "what" should reappear in text

**Expected**: Actual deleted text is captured and can be restored

---

### Issue #4: Reject Insertion Not Removing Text
**Status**: Implemented but needs testing

**What to test**:
1. Enable Track Changes
2. Type some new text
3. Select the insertion change in panel
4. Click "Reject"
5. Text should disappear from editor

**Expected**: Rejecting an insertion removes the inserted text

---

## 🧪 Complete Testing Checklist

### Basic Functionality Tests

#### Test 1: Enable/Disable Toggle
- [ ] Start Manuskript
- [ ] Open Track Changes panel
- [ ] Current state shows in panel title ("ON" or "OFF")
- [ ] **Uncheck** "Enable Track Changes"
  - [ ] Popup confirms "DISABLED"
  - [ ] Panel title shows "- OFF"
- [ ] Type text
  - [ ] NO new changes appear in panel
- [ ] **Check** "Enable Track Changes"
  - [ ] Popup confirms "ENABLED"
  - [ ] Panel title shows "- ON"
- [ ] Type text
  - [ ] New changes appear in panel

#### Test 2: Insertion Tracking
- [ ] Enable Track Changes
- [ ] Type "Hello world"
- [ ] Track Changes panel shows insertions
  - [ ] Each character/word shows as insertion
  - [ ] User name visible (your system username)
  - [ ] Timestamp shows "X minutes ago"

#### Test 3: Deletion Tracking
- [ ] Enable Track Changes
- [ ] Type "The quick brown fox"
- [ ] Delete "quick "
- [ ] Track Changes panel shows deletion
  - [ ] Content shows "quick " (actual text, not placeholder)
  - [ ] Marked as deletion with red color

#### Test 4: Accept Changes
- [ ] Create some insertions (type text)
- [ ] Select a change in panel
- [ ] Click "Accept"
- [ ] Change disappears from pending list
- [ ] Text remains in editor

#### Test 5: Reject Insertions
- [ ] Enable Track Changes
- [ ] Type "NEW TEXT"
- [ ] Select the insertion in panel
- [ ] Click "Reject"
- [ ] Text "NEW TEXT" disappears from editor
- [ ] Change moves to rejected list

#### Test 6: Reject Deletions
- [ ] Enable Track Changes
- [ ] Type "Test text here"
- [ ] Delete "text "
- [ ] Select the deletion in panel
- [ ] Click "Reject"
- [ ] Text "text " reappears in editor
- [ ] Change moves to rejected list

#### Test 7: Bulk Operations
- [ ] Create multiple changes (insertions and deletions)
- [ ] Click "Accept All"
- [ ] All changes should be accepted
- [ ] OR click "Reject All"
- [ ] Confirm dialog appears
- [ ] All changes should be rejected/cleared

#### Test 8: Save/Load Persistence
- [ ] Enable Track Changes
- [ ] Make some changes
- [ ] Save project (Ctrl+S)
- [ ] Check project folder for `trackchanges.xml`
- [ ] Close Manuskript
- [ ] Reopen project
- [ ] Track Changes panel shows saved changes
- [ ] "Enable Track Changes" state is restored

#### Test 9: Filter Buttons
- [ ] Create some insertions and deletions
- [ ] Click "All" filter - shows all changes
- [ ] Click "+" filter - shows only insertions
- [ ] Click "-" filter - shows only deletions

#### Test 10: Navigation
- [ ] Create multiple changes
- [ ] Click "Previous" / "Next" buttons
- [ ] Selection cycles through changes in list

---

## ✅ Recently Implemented (2025-12-17)

### 1. Inline Visual Highlighting
**Status**: ✅ IMPLEMENTED

Uses `QTextEdit.setExtraSelections()` for overlay highlighting without conflicts with markdown syntax highlighter:
- Green background + underline for insertions
- Red background for deletion markers
- Tooltips on hover showing user and content
- Auto-updates when changes occur
- Connected to TrackChangesManager signals

**Implementation in**: `manuskript/ui/views/textEditView.py` - `_updateTrackChangesHighlighting()` method

---

### 2. View Mode Toggle (Show Markup vs Clean View)
**Status**: ✅ IMPLEMENTED

- View dropdown now works correctly
- "Show Markup" (index 0) shows inline highlighting
- "Clean View" (index 1) hides all highlighting
- All editors refresh when view mode changes

**Implementation in**: `manuskript/ui/views/trackChangesView.py` - `viewModeChanged()` and `_refreshAllEditors()`

---

### 3. Keyboard Shortcuts
**Status**: ✅ IMPLEMENTED

Available shortcuts:
- `Ctrl+Shift+E` - Toggle track changes on/off
- `Ctrl+Shift+A` - Accept current change
- `Ctrl+Shift+R` - Reject current change
- `Alt+Down` - Navigate to next change
- `Alt+Up` - Navigate to previous change

**Implementation in**: `manuskript/mainWindow.py` - `_setupTrackChangesShortcuts()` method

---

### 4. Change Merging (Improved)
**Status**: ✅ IMPROVED

- Increased merge time window from 500ms to 1 second
- Added debug logging to help trace merge decisions
- Improved adjacency detection for insertions and deletions

**Implementation in**: `manuskript/models/trackChanges.py` - `_shouldMerge()` method

---

## ❌ Missing Features (Not Yet Implemented)

### High Priority

#### 1. Comments Functionality
**Status**: UI exists, not implemented

**What's needed**:
- Select text in editor
- Click "Comment" button
- Dialog to enter comment text
- Create TrackedComment object
- Display comments in panel
- Link comments to text ranges
- Mark comments as resolved

---

#### 2. Position Recalculation
**Status**: Implemented but may have bugs

**Known issue**: After accepting/rejecting changes, positions of subsequent changes may be incorrect

**What to test**:
- Create multiple changes at different positions
- Accept/reject one in the middle
- Check if remaining changes still point to correct text

---

### Medium Priority

#### 3. Color Customization
**Not implemented**

**What's needed**:
- Settings UI for change colors
- Option to use different colors per user
- Integration with existing theme system

---

#### 8. Conflict Resolution
**Not implemented**

**What happens**:
- Multiple changes at same position
- Overlapping changes
- Changes on deleted text

**Needs**: Strategy for handling conflicts

---

### Low Priority

#### 9. Change Statistics
**Not implemented**

**Ideas**:
- Show count of pending/accepted/rejected changes
- Word count added/removed
- Timeline view of changes

---

#### 10. Export Changes Report
**Not implemented**

**Ideas**:
- Export list of changes to HTML/PDF
- Include change details, user, timestamp
- Useful for editors/reviewers

---

## 🔧 Technical Debt & Code Cleanup

### Debug Code to Remove

**File**: `manuskript/mainWindow.py` (lines ~910-919)
```python
# Remove these debug print statements:
print(f"DEBUG: About to create trackChangesView...")
print(f"DEBUG: Created trackChangesView: ...")
print(f"DEBUG: Set objectName for trackChangesView")
```

**File**: `manuskript/ui/views/trackChangesView.py` (lines ~187-189)
```python
# Remove or change to DEBUG level:
LOGGER.warning(f"TOGGLE: Track changes {'ENABLED' if enabled else 'DISABLED'}")
```

**File**: `manuskript/ui/views/textEditView.py` (lines ~392-395)
```python
# Remove or change to DEBUG level:
LOGGER.debug(f"Track changes disabled, skipping change at position {position}")
LOGGER.debug(f"Track changes enabled, processing change at position {position}...")
```

---

### Code to Refactor

#### 1. _updateEditorView() - ✅ FIXED
**File**: `manuskript/ui/views/trackChangesView.py`

Now calls `_refreshAllEditors()` which finds all textEditView instances and triggers their highlighting update.

---

#### 2. Deletion Text Capture Edge Cases
**File**: `manuskript/ui/views/textEditView.py` (line ~430-442)

Issues:
- May not capture multi-line deletions correctly
- Unicode handling for special characters
- Performance with large deletions

---

#### 3. Change Position Calculation
**File**: `manuskript/models/trackChanges.py` (acceptChange/rejectChange methods)

Needs:
- Better algorithm for position recalculation
- Handle multiple changes at same position
- Maintain position consistency across merges

---

## 🚀 Next Steps - Priority Order

### ✅ Completed (2025-12-17)
1. ✅ **Test the toggle** - Verify on/off actually works
2. ✅ **Test deletion capture** - Verify actual text is captured
3. ✅ **Test reject functionality** - Verify text is added/removed correctly
4. ✅ **Clear old data** - Use "Reject All" to clean up `<deleted text>` entries
5. ✅ **Fix change merging** - Improved time window (1 second) and adjacency detection
6. ✅ **Add inline highlighting** - Using QTextEdit.setExtraSelections() overlay
7. ✅ **Implement view mode toggle** - Show markup vs clean view works
8. ✅ **Add keyboard shortcuts** - Ctrl+Shift+E/A/R, Alt+Up/Down

### Short Term (Next)
9. **Implement comments** - Allow adding notes to changes
10. **Fix position calculation bugs** - Handle edge cases
11. **Add conflict resolution** - Handle overlapping changes
12. **Performance optimization** - Test with large documents

### Long Term (Nice to Have)
13. **Statistics & reporting** - Change counts, timeline
14. **Export functionality** - Generate reports
15. **Color customization** - Per-user colors, themes
16. **Integration with git** - Sync with version control

---

## 📝 Testing Notes Template

Use this to record your test results:

```markdown
## Test Session: [Date]

### Test 1: Toggle Enable/Disable
- Started with: [ON/OFF]
- Unchecked box: [✅ popup appeared / ❌ no feedback]
- Typed text: [✅ no changes tracked / ❌ changes still tracked]
- Checked box: [✅ popup appeared / ❌ no feedback]
- Typed text: [✅ changes tracked / ❌ not tracked]

### Test 2: Deletion Capture
- Deleted text: "[text here]"
- Panel shows: [✅ actual text / ❌ <deleted text>]
- Rejected change: [✅ text restored / ❌ placeholder inserted]

### Test 3: Reject Insertion
- Typed text: "[text here]"
- Rejected change: [✅ text removed / ❌ text remains]

### Issues Found:
1. [Describe issue]
2. [Describe issue]

### Performance Notes:
- Load time: [fast/slow]
- Responsiveness: [good/laggy]
- Memory usage: [normal/high]
```

---

## 📂 Important Files Reference

### Core Logic
- `manuskript/models/trackChanges.py` - Data model, change management
- `manuskript/models/outlineItem.py` - trackChangesManager integration
- `manuskript/load_save/version_1.py` - XML save/load functions

### UI Components
- `manuskript/ui/views/trackChangesView.py` - Panel logic
- `manuskript/ui/views/trackChangesView_ui.ui` - Panel UI design
- `manuskript/ui/views/textEditView.py` - Change capture in editor

### Integration
- `manuskript/mainWindow.py` - Panel registration
- `manuskript/settings.py` - Track changes settings
- `manuskript/ui/highlighters/trackChangesHighlighter.py` - Visual markup (not integrated)

### Storage
- `[project]/trackchanges.xml` - Saved changes data

---

## 🆘 Troubleshooting

### Problem: Changes tracked when toggle is OFF
**Solution**:
1. Check logs for "TOGGLE: DISABLED" message
2. Verify `settings.trackChangesEnabled` is False
3. Restart Manuskript
4. May need to close and reopen the outline item

### Problem: Can't see Track Changes panel
**Solution**:
1. Go to Editor tab (TabRedac)
2. Look for vertical buttons on right side
3. Click "Track Changes" button
4. Panel should slide out from right

### Problem: "Reject All" not working
**Solution**:
1. Check if you have items selected in outline
2. Panel must have an active outline item
3. Try selecting a different item then back

### Problem: Performance slow with many changes
**Solution**:
1. Use "Accept All" or "Reject All" to clear old changes
2. Save project to persist cleared state
3. Consider implementing change consolidation
4. May need to increase merge timer (currently 500ms)

### Problem: Deleted text shows as `<deleted text>`
**Reason**: These are old changes from before deletion capture was fixed

**Solution**:
1. Click "Reject All" to clear them
2. Save project
3. Future deletions will capture actual text

---

## 💡 Tips for Tomorrow

1. **Start fresh**:
   - Open the project
   - Click "Reject All" to clear old changes
   - Save the project
   - Close and reopen Manuskript

2. **Test systematically**:
   - Follow the testing checklist in order
   - Take notes on what works/doesn't work
   - Use the test notes template above

3. **Check the logs** if things seem broken:
   ```bash
   tail -f ~/Library/Application\ Support/manuskript/manuskript/logs/*.log | grep -i "track"
   ```

4. **Priority issues to verify**:
   - Toggle actually prevents tracking when OFF
   - Deletion capture shows real text
   - Reject properly modifies document

5. **Quick wins to implement**:
   - Add keyboard shortcuts (easy)
   - Integrate inline highlighting (moderate)
   - Fix change merging (moderate)

---

## 📞 Questions to Consider

1. **Should we save rejected changes?**
   - Currently they're saved to trackchanges.xml
   - Could add option to purge them
   - Useful for audit trail vs. clutter

2. **How to handle change conflicts?**
   - Accept first change wins?
   - Reject conflicting change?
   - Show warning dialog?

3. **Character-level vs word-level tracking?**
   - Currently tracks every character
   - Could group into words for cleaner display
   - Trade-off: precision vs. usability

4. **Anonymous mode?**
   - Option to hide usernames?
   - Useful for privacy
   - Or use custom username per project

---

**Good luck tomorrow! 🎉 You've made great progress on this feature!**
