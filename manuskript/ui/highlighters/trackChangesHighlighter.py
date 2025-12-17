#!/usr/bin/env python
# --!-- coding: utf8 --!--

"""
Track Changes Highlighter

Provides visual highlighting of tracked changes in the text editor.
Shows insertions with green underline/background and deletions with red markers.
Works as an overlay on top of existing syntax highlighting.
"""

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QBrush, QFont
from PyQt5.QtWidgets import QApplication

from manuskript.models.trackChanges import ChangeType, ChangeStatus
from manuskript import settings

import logging
LOGGER = logging.getLogger(__name__)


class TrackChangesHighlighter(QSyntaxHighlighter):
    """
    Syntax highlighter overlay for displaying tracked changes.

    Applies visual formatting to show insertions (green) and deletions (red)
    on top of the existing markdown/syntax highlighting.
    """

    def __init__(self, document, trackChangesManager):
        """
        Initialize the track changes highlighter.

        Args:
            document: QTextDocument to highlight
            trackChangesManager: TrackChangesManager instance containing changes
        """
        super().__init__(document)

        self.tcm = trackChangesManager
        self._enabled = settings.trackChangesShowInline

        # Color scheme for tracked changes
        self.insertionColor = QColor("#00AA00")        # Green text
        self.deletionColor = QColor("#AA0000")          # Red text
        self.insertionBg = QColor(0, 170, 0, 30)        # Light green background
        self.deletionBg = QColor(170, 0, 0, 30)         # Light red background

        # Connect to changes updates
        if self.tcm:
            self.tcm.changesUpdated.connect(self.rehighlight)

    def setEnabled(self, enabled):
        """
        Enable or disable change highlighting.

        Args:
            enabled: True to show changes, False to hide
        """
        self._enabled = enabled
        self.rehighlight()

    def highlightBlock(self, text):
        """
        Apply change formatting to the current text block.

        This is called automatically by Qt for each visible text block.

        Args:
            text: The text content of the current block
        """
        if not self._enabled or not self.tcm:
            return

        block = self.currentBlock()
        block_position = block.position()
        block_length = len(text)

        # Get all pending changes from the manager
        for change in self.tcm.pending_changes:
            if change.status != ChangeStatus.PENDING:
                continue

            # Check if this change overlaps with the current block
            if self._changeOverlapsBlock(change, block_position, block_length):
                self._formatChange(change, block_position, block_length)

    def _changeOverlapsBlock(self, change, block_position, block_length):
        """
        Check if a change overlaps with the current text block.

        Args:
            change: TrackedChange object
            block_position: Starting position of the block in document
            block_length: Length of the block text

        Returns:
            True if the change affects this block
        """
        change_start = change.position

        if change.type == ChangeType.INSERTION:
            change_end = change.position + len(change.content)
        else:  # DELETION
            change_end = change.position + 1  # Deletion marker at position

        block_end = block_position + block_length

        # Check for overlap
        return not (change_end <= block_position or change_start >= block_end)

    def _formatChange(self, change, block_position, block_length):
        """
        Apply visual formatting for a single change.

        Args:
            change: TrackedChange object to format
            block_position: Starting position of current block
            block_length: Length of current block
        """
        if change.type == ChangeType.INSERTION:
            self._formatInsertion(change, block_position, block_length)
        elif change.type == ChangeType.DELETION:
            self._formatDeletion(change, block_position, block_length)

    def _formatInsertion(self, change, block_position, block_length):
        """
        Format an insertion with green underline and background.

        Args:
            change: TrackedChange for insertion
            block_position: Block start position
            block_length: Block length
        """
        # Calculate relative position within this block
        change_start = change.position
        change_end = change.position + len(change.content)

        # Clip to current block boundaries
        rel_start = max(0, change_start - block_position)
        rel_end = min(block_length, change_end - block_position)

        if rel_end <= rel_start:
            return

        # Create format for insertion
        fmt = QTextCharFormat()
        fmt.setFontUnderline(True)
        fmt.setUnderlineColor(self.insertionColor)
        fmt.setUnderlineStyle(QTextCharFormat.SingleUnderline)
        fmt.setBackground(QBrush(self.insertionBg))

        # Set tooltip with change info
        tooltip = f"Insertion by {change.user}\n{self._formatTimestamp(change.timestamp)}\n\nContent: {change.content[:50]}"
        fmt.setToolTip(tooltip)

        self.setFormat(rel_start, rel_end - rel_start, fmt)

    def _formatDeletion(self, change, block_position, block_length):
        """
        Format a deletion with red marker.

        For deletions, we show a marker character (▼) at the deletion point
        with red styling and a tooltip showing the deleted text.

        Args:
            change: TrackedChange for deletion
            block_position: Block start position
            block_length: Block length
        """
        # Deletion position
        del_pos = change.position

        # Check if deletion marker is in this block
        if del_pos < block_position or del_pos >= block_position + block_length:
            return

        rel_pos = del_pos - block_position

        # We can't actually insert a marker character here (that would modify the document)
        # Instead, we format the character at the deletion position with special styling
        # to indicate a deletion occurred before it

        # If at end of block, format the last character
        if rel_pos >= block_length:
            rel_pos = block_length - 1

        if rel_pos < 0:
            return

        # Create format for deletion indicator
        fmt = QTextCharFormat()
        fmt.setBackground(QBrush(self.deletionBg))
        fmt.setForeground(QBrush(self.deletionColor))

        # Set tooltip with deleted content
        tooltip = f"Deletion by {change.user}\n{self._formatTimestamp(change.timestamp)}\n\nDeleted: {change.content[:100]}"
        fmt.setToolTip(tooltip)

        # Format one character at deletion point
        self.setFormat(rel_pos, 1, fmt)

    def _formatTimestamp(self, timestamp):
        """
        Format a timestamp for display.

        Args:
            timestamp: Unix timestamp (float)

        Returns:
            Formatted time string (e.g., "2 minutes ago")
        """
        from datetime import datetime

        try:
            dt = datetime.fromtimestamp(timestamp)
            now = datetime.now()
            diff = now - dt

            seconds = diff.total_seconds()

            if seconds < 60:
                return "just now"
            elif seconds < 3600:
                minutes = int(seconds / 60)
                return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
            elif seconds < 86400:
                hours = int(seconds / 3600)
                return f"{hours} hour{'s' if hours != 1 else ''} ago"
            else:
                days = int(seconds / 86400)
                return f"{days} day{'s' if days != 1 else ''} ago"
        except:
            return "recently"

    def updateSettings(self):
        """Update highlighter based on current settings."""
        self._enabled = settings.trackChangesShowInline
        self.rehighlight()
