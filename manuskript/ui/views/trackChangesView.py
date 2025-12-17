#!/usr/bin/env python
# --!-- coding: utf8 --!--

"""
Track Changes View Panel

Displays tracked changes and comments for the selected outline item.
Provides UI for accepting/rejecting changes and navigating through them.
"""

from PyQt5.QtWidgets import (QWidget, QListWidgetItem, QMessageBox, QInputDialog,
                             QLabel, QHBoxLayout, QVBoxLayout, QFrame, QSizePolicy)
from PyQt5.QtCore import QModelIndex, Qt, QSize
from PyQt5.QtGui import QColor, QBrush, QFont
from datetime import datetime

from manuskript.ui.views.trackChangesView_ui import Ui_trackChangesView
from manuskript.models.trackChanges import ChangeType, ChangeStatus
from manuskript import settings

import logging
LOGGER = logging.getLogger(__name__)


class ChangeCardWidget(QFrame):
    """
    Google Docs-style card widget for displaying a single tracked change.
    Shows avatar with initials, username, timestamp, action type, and content preview.
    """

    # Color palette for user avatars (cycle through these)
    AVATAR_COLORS = [
        "#4285f4",  # Blue
        "#ea4335",  # Red
        "#fbbc05",  # Yellow
        "#34a853",  # Green
        "#ff6d01",  # Orange
        "#46bdc6",  # Teal
        "#7baaf7",  # Light blue
        "#f07b72",  # Salmon
    ]

    def __init__(self, change, parent=None):
        super().__init__(parent)
        self.change = change
        self._setupUI()

    def _setupUI(self):
        """Set up the card UI layout."""
        self.setFrameStyle(QFrame.StyledPanel | QFrame.Raised)
        self.setStyleSheet("""
            ChangeCardWidget {
                background-color: #2d2d2d;
                border: 1px solid #3d3d3d;
                border-radius: 8px;
                margin: 2px;
                padding: 4px;
            }
            ChangeCardWidget:hover {
                background-color: #353535;
                border-color: #4d4d4d;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        # Avatar circle with initials
        avatar = self._createAvatar()
        layout.addWidget(avatar)

        # Info section (vertical layout)
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        # Header row: Username + timestamp
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)

        username_label = QLabel(f"<b>{self.change.user}</b>")
        username_label.setStyleSheet("color: #ffffff; font-size: 12px;")

        timestamp_label = QLabel(self._formatTimestamp())
        timestamp_label.setStyleSheet("color: #888888; font-size: 11px;")

        header_layout.addWidget(username_label)
        header_layout.addWidget(timestamp_label)
        header_layout.addStretch()

        # Content row: Action type + preview
        action_type = "Add:" if self.change.type == ChangeType.INSERTION else "Delete:"
        action_color = "#00AA00" if self.change.type == ChangeType.INSERTION else "#AA0000"
        preview_text = self.change.get_display_text(50)

        content_label = QLabel(f'<span style="color: {action_color}; font-weight: bold;">{action_type}</span> "{preview_text}"')
        content_label.setStyleSheet("color: #cccccc; font-size: 11px;")
        content_label.setWordWrap(True)

        info_layout.addLayout(header_layout)
        info_layout.addWidget(content_label)

        layout.addLayout(info_layout, 1)  # Stretch factor 1 to fill space

    def _createAvatar(self):
        """Create the avatar circle with user initials."""
        initials = self._getInitials(self.change.user)
        color = self._getColorForUser(self.change.user)

        avatar = QLabel(initials)
        avatar.setAlignment(Qt.AlignCenter)
        avatar.setFixedSize(32, 32)
        avatar.setStyleSheet(f"""
            background-color: {color};
            color: white;
            border-radius: 16px;
            font-weight: bold;
            font-size: 12px;
        """)
        return avatar

    def _getInitials(self, username):
        """Extract initials from username."""
        if not username:
            return "?"
        parts = username.split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        return username[:2].upper()

    def _getColorForUser(self, username):
        """Get a consistent color for a username."""
        # Use hash to get consistent color per user
        color_index = hash(username) % len(self.AVATAR_COLORS)
        return self.AVATAR_COLORS[color_index]

    def _formatTimestamp(self):
        """Format timestamp as '4:08 PM Today' or 'Dec 17, 4:08 PM'."""
        try:
            dt = datetime.fromtimestamp(self.change.timestamp)
            now = datetime.now()

            if dt.date() == now.date():
                return dt.strftime("%I:%M %p Today").lstrip("0")
            else:
                return dt.strftime("%b %d, %I:%M %p").replace(" 0", " ")
        except:
            return "Unknown time"

    def sizeHint(self):
        """Return the preferred size for this widget."""
        return QSize(250, 70)


class trackChangesView(QWidget, Ui_trackChangesView):
    """
    Panel for viewing and managing tracked changes.

    Displays a list of all pending changes for the currently selected
    outline item, with controls to accept, reject, and navigate changes.
    """

    def __init__(self, parent=None):
        QWidget.__init__(self, parent)
        self.setupUi(self)

        self._currentItem = None
        self._currentFilter = "all"

        # Connect signals
        self.chkTrackChanges.toggled.connect(self.toggleTrackChanges)
        self.cmbViewMode.currentIndexChanged.connect(self.viewModeChanged)

        # Filter buttons
        self.btnFilterAll.clicked.connect(lambda: self.setFilter("all"))
        self.btnFilterInsertions.clicked.connect(lambda: self.setFilter("insertions"))
        self.btnFilterDeletions.clicked.connect(lambda: self.setFilter("deletions"))
        self.btnFilterComments.clicked.connect(lambda: self.setFilter("comments"))

        # Action buttons
        self.btnAccept.clicked.connect(self.acceptSelected)
        self.btnReject.clicked.connect(self.rejectSelected)
        self.btnAddComment.clicked.connect(self.addComment)

        # Navigation buttons
        self.btnPrevious.clicked.connect(self.navigatePrevious)
        self.btnNext.clicked.connect(self.navigateNext)
        self.btnAcceptAll.clicked.connect(self.acceptAll)
        self.btnRejectAll.clicked.connect(self.rejectAll)

        # List selection
        self.lstChanges.currentItemChanged.connect(self.changeSelected)

        # Initialize state
        self.chkTrackChanges.setChecked(settings.trackChangesEnabled)
        self.cmbViewMode.setCurrentIndex(0 if settings.trackChangesShowInline else 1)

        # Initially disabled until an item is selected
        self.setEnabled(False)

    def setCurrentOutlineItem(self, selection):
        """
        Called when outline item selection changes.
        Updates panel to show changes for the selected item.

        Args:
            selection: QItemSelection or QItemSelectionModel
        """
        # Handle both QItemSelection and QItemSelectionModel
        if hasattr(selection, 'selectedIndexes'):
            indexes = selection.selectedIndexes()
        elif hasattr(selection, 'indexes'):
            indexes = selection.indexes()
        else:
            indexes = []

        # Get first selected index
        index = None
        for idx in indexes:
            if idx.column() == 0:  # Only consider column 0
                index = idx
                break

        if not index or not index.isValid():
            self.setEnabled(False)
            self._currentItem = None
            self.lstChanges.clear()
            return

        self.setEnabled(True)
        self._currentItem = index.internalPointer()

        # Connect to track changes manager signals if available
        if self._currentItem and hasattr(self._currentItem, 'trackChangesManager'):
            tcm = self._currentItem.trackChangesManager
            if tcm:
                # Disconnect previous connections
                try:
                    tcm.changesUpdated.disconnect(self.refreshChanges)
                except:
                    pass
                # Connect to updates
                tcm.changesUpdated.connect(self.refreshChanges)

        self.refreshChanges()

    def refreshChanges(self):
        """Reload all changes from the current item's TrackChangesManager"""
        self.lstChanges.clear()

        if not self._currentItem:
            return

        # Get track changes manager
        if not hasattr(self._currentItem, 'getTrackChangesManager'):
            return

        tcm = self._currentItem.getTrackChangesManager()

        # Get filtered changes
        changes = self._getFilteredChanges(tcm)

        # Add to list
        for change in changes:
            self._addChangeToList(change)

        # Update status
        count = len(changes)
        self.setWindowTitle(f"Track Changes ({count})")

    def _getFilteredChanges(self, tcm):
        """Get changes based on current filter"""
        all_changes = tcm.pending_changes

        if self._currentFilter == "all":
            return all_changes
        elif self._currentFilter == "insertions":
            return [c for c in all_changes if c.type == ChangeType.INSERTION]
        elif self._currentFilter == "deletions":
            return [c for c in all_changes if c.type == ChangeType.DELETION]
        elif self._currentFilter == "comments":
            # TODO: Implement comment filtering
            return []

        return all_changes

    def _addChangeToList(self, change):
        """Add a single change to the list widget as a Google Docs-style card."""
        # Create the card widget
        card_widget = ChangeCardWidget(change)

        # Create list item to hold the widget
        item = QListWidgetItem()
        item.setData(Qt.UserRole, change.id)
        item.setSizeHint(card_widget.sizeHint())

        # Add to list and set widget
        self.lstChanges.addItem(item)
        self.lstChanges.setItemWidget(item, card_widget)

    def setFilter(self, filter_type):
        """Set the current filter and update button states"""
        self._currentFilter = filter_type

        # Update button checked states
        self.btnFilterAll.setChecked(filter_type == "all")
        self.btnFilterInsertions.setChecked(filter_type == "insertions")
        self.btnFilterDeletions.setChecked(filter_type == "deletions")
        self.btnFilterComments.setChecked(filter_type == "comments")

        self.refreshChanges()

    def toggleTrackChanges(self, enabled):
        """Toggle track changes on/off"""
        LOGGER.info(f"Track changes {'ENABLED' if enabled else 'DISABLED'}")
        settings.trackChangesEnabled = enabled

        # Update the group title to show status
        status = "ON" if enabled else "OFF"
        self.grpTrackingSettings.setTitle(f"Tracking Settings - {status}")

        if enabled:
            self.refreshChanges()

    def viewModeChanged(self, index):
        """Handle view mode change (markup vs clean)"""
        # 0 = Show Markup, 1 = Clean View
        settings.trackChangesShowInline = (index == 0)
        LOGGER.info(f"View mode: {'markup' if index == 0 else 'clean'}")

        # Refresh all textEditView instances to update highlighting
        self._refreshAllEditors()

    def changeSelected(self, current, previous):
        """Handle change selection in list - also navigate editor to change"""
        if not current:
            return

        # Enable/disable action buttons based on selection
        has_selection = current is not None
        self.btnAccept.setEnabled(has_selection)
        self.btnReject.setEnabled(has_selection)

        # Navigate editor to change position
        if self._currentItem and current:
            change_id = current.data(Qt.UserRole)
            tcm = self._currentItem.getTrackChangesManager()
            change = next((c for c in tcm.pending_changes if c.id == change_id), None)

            if change:
                content_length = len(change.content) if change.content else 0
                self._navigateEditorToPosition(change.position, content_length)

    def _navigateEditorToPosition(self, position, length):
        """Navigate the main editor to a specific position and select the text"""
        try:
            from manuskript.functions import mainWindow
            from PyQt5.QtGui import QTextCursor

            mw = mainWindow()
            if mw and hasattr(mw, 'mainEditor'):
                editor = mw.mainEditor
                cursor = editor.textCursor()
                cursor.setPosition(position)
                if length > 0:
                    cursor.setPosition(position + length, QTextCursor.KeepAnchor)  # Select the text
                editor.setTextCursor(cursor)
                editor.ensureCursorVisible()
                LOGGER.debug(f"Navigated editor to position {position}")
        except Exception as e:
            LOGGER.warning(f"Could not navigate editor: {e}")

    def highlightChangeById(self, change_id):
        """Highlight (select) a specific change card by ID - called when text is clicked"""
        if not change_id:
            # Clear selection if no change at cursor
            return

        for i in range(self.lstChanges.count()):
            item = self.lstChanges.item(i)
            if item and item.data(Qt.UserRole) == change_id:
                # Block signals to prevent recursive navigation
                self.lstChanges.blockSignals(True)
                self.lstChanges.setCurrentItem(item)
                self.lstChanges.scrollToItem(item)
                self.lstChanges.blockSignals(False)
                LOGGER.debug(f"Highlighted change card: {change_id}")
                break

    def acceptSelected(self):
        """Accept the currently selected change"""
        current_item = self.lstChanges.currentItem()
        if not current_item or not self._currentItem:
            return

        change_id = current_item.data(Qt.UserRole)
        tcm = self._currentItem.getTrackChangesManager()

        try:
            # Get the change before accepting it
            change = next((c for c in tcm.pending_changes if c.id == change_id), None)
            if not change:
                return

            # Accept the change (moves it to accepted list)
            tcm.acceptChange(change_id)
            LOGGER.info(f"Accepted change: {change_id}")

            # For insertions: text is already in document, nothing to do
            # For deletions: text is already removed, nothing to do
            # Just refresh the UI
            self.refreshChanges()

        except Exception as e:
            LOGGER.error(f"Error accepting change: {e}")
            QMessageBox.warning(self, "Error", f"Failed to accept change: {e}")

    def rejectSelected(self):
        """Reject the currently selected change"""
        current_item = self.lstChanges.currentItem()
        if not current_item or not self._currentItem:
            return

        change_id = current_item.data(Qt.UserRole)
        tcm = self._currentItem.getTrackChangesManager()

        try:
            # Get the change before rejecting it
            change = next((c for c in tcm.pending_changes if c.id == change_id), None)
            if not change:
                return

            # Temporarily disable track changes to avoid tracking our own edits
            was_enabled = settings.trackChangesEnabled
            settings.trackChangesEnabled = False

            # Get the model index for this item
            from manuskript.functions import mainWindow
            from manuskript.enums import Outline
            mw = mainWindow()
            index = self._getModelIndexForItem(self._currentItem)

            if index and index.isValid():
                # Get the text column
                text_index = index.sibling(index.row(), Outline.text)
                current_text = text_index.data()

                if change.type == ChangeType.INSERTION:
                    # Remove the inserted text
                    if current_text and len(current_text) >= change.position + len(change.content):
                        new_text = current_text[:change.position] + current_text[change.position + len(change.content):]
                        text_index.model().setData(text_index, new_text)
                        LOGGER.info(f"Removed insertion at position {change.position}")

                elif change.type == ChangeType.DELETION:
                    # Restore deleted text (if we have it)
                    if change.content != "<deleted text>":
                        if current_text:
                            new_text = current_text[:change.position] + change.content + current_text[change.position:]
                        else:
                            new_text = change.content
                        text_index.model().setData(text_index, new_text)
                        LOGGER.info(f"Restored deletion at position {change.position}")
                    else:
                        LOGGER.warning("Cannot restore deletion - content was not captured")

            # Reject the change (moves it to rejected list)
            tcm.rejectChange(change_id)
            LOGGER.info(f"Rejected change: {change_id}")

            # Re-enable track changes
            settings.trackChangesEnabled = was_enabled

            # Refresh the list
            self.refreshChanges()

        except Exception as e:
            # Make sure to re-enable track changes even if there's an error
            settings.trackChangesEnabled = was_enabled
            LOGGER.error(f"Error rejecting change: {e}", exc_info=True)
            QMessageBox.warning(self, "Error", f"Failed to reject change: {e}")

    def rejectAll(self):
        """Reject all pending changes"""
        if not self._currentItem:
            return

        tcm = self._currentItem.getTrackChangesManager()
        count = len(tcm.pending_changes)

        if count == 0:
            return

        # Ask for confirmation
        reply = QMessageBox.question(
            self,
            "Reject All Changes",
            f"Are you sure you want to reject all {count} pending changes?",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # Temporarily disable tracking
            was_enabled = settings.trackChangesEnabled
            settings.trackChangesEnabled = False

            # Reject all changes
            # Work backwards to avoid position issues
            for change in reversed(tcm.pending_changes[:]):
                try:
                    tcm.rejectChange(change.id)
                except Exception as e:
                    LOGGER.error(f"Error rejecting change {change.id}: {e}")

            # Re-enable tracking
            settings.trackChangesEnabled = was_enabled

            self.refreshChanges()
            QMessageBox.information(self, "Complete", f"Rejected {count} changes")

    def acceptAll(self):
        """Accept all pending changes"""
        if not self._currentItem:
            return

        tcm = self._currentItem.getTrackChangesManager()
        count = len(tcm.pending_changes)

        if count == 0:
            return

        # Confirm with user
        reply = QMessageBox.question(
            self,
            "Accept All Changes",
            f"Accept all {count} pending changes?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                tcm.acceptAllChanges()
                LOGGER.info(f"Accepted all {count} changes")
                self.refreshChanges()
                self._updateEditorView()
            except Exception as e:
                LOGGER.error(f"Error accepting all changes: {e}")
                QMessageBox.warning(self, "Error", f"Failed to accept all changes: {e}")

    def navigatePrevious(self):
        """Navigate to previous change in list"""
        current_row = self.lstChanges.currentRow()
        if current_row > 0:
            self.lstChanges.setCurrentRow(current_row - 1)

    def navigateNext(self):
        """Navigate to next change in list"""
        current_row = self.lstChanges.currentRow()
        if current_row < self.lstChanges.count() - 1:
            self.lstChanges.setCurrentRow(current_row + 1)

    def addComment(self):
        """Add a comment to the current selection in the editor"""
        # TODO: Implement comment functionality
        # For now, show a simple input dialog
        text, ok = QInputDialog.getText(
            self,
            "Add Comment",
            "Enter your comment:"
        )

        if ok and text:
            # TODO: Create TrackedComment and add to manager
            LOGGER.info(f"Comment added: {text}")
            QMessageBox.information(self, "Comment", "Comment feature coming soon!")

    def _getModelIndexForItem(self, item):
        """
        Get the QModelIndex for an outline item.

        Args:
            item: outlineItem instance

        Returns:
            QModelIndex or None
        """
        try:
            from manuskript.functions import mainWindow
            mw = mainWindow()
            if not mw or not hasattr(mw, 'mdlOutline'):
                return None

            model = mw.mdlOutline
            return model.indexFromItem(item)
        except Exception as e:
            LOGGER.error(f"Error getting model index: {e}")
            return None

    def _updateEditorView(self):
        """Trigger editor to refresh its display"""
        self._refreshAllEditors()

    def _refreshAllEditors(self):
        """Refresh track changes highlighting in all open editors"""
        try:
            from manuskript.functions import mainWindow
            from manuskript.ui.views.textEditView import textEditView
            from PyQt5.QtCore import QRegExp

            mw = mainWindow()
            if not mw:
                return

            # Find all textEditView instances and refresh their highlighting
            editors = mw.findChildren(textEditView, QRegExp(".*"))
            for editor in editors:
                if hasattr(editor, 'refreshTrackChangesHighlighting'):
                    editor.refreshTrackChangesHighlighting()

            LOGGER.debug(f"Refreshed track changes highlighting in {len(editors)} editors")

        except Exception as e:
            LOGGER.warning(f"Could not refresh editors: {e}")
