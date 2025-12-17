#!/usr/bin/env python
# --!-- coding: utf8 --!--

"""
Track Changes System for Manuskript

This module provides Google Docs-style track changes functionality with:
- Character-level change tracking (insertions/deletions)
- User attribution and timestamps
- Intelligent merging of rapid edits
- Comments anchored to text positions
- Accept/reject workflow

Main components:
- TrackedChange: Represents a single edit (insertion or deletion)
- TrackedComment: Represents a comment anchored to text
- TrackChangesManager: Manages all changes for an outline item
"""

import time
import random
import getpass
from enum import IntEnum
from dataclasses import dataclass, field
from typing import List, Optional

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

import logging
LOGGER = logging.getLogger(__name__)


class ChangeType(IntEnum):
    """Type of tracked change"""
    INSERTION = 0
    DELETION = 1
    FORMATTING = 2  # Reserved for future extension


class ChangeStatus(IntEnum):
    """Status of a tracked change"""
    PENDING = 0      # Awaiting review
    ACCEPTED = 1     # Approved and merged
    REJECTED = 2     # Declined and removed


@dataclass
class TrackedChange:
    """
    Represents a single character-level change in the document.

    Position tracking uses absolute character positions from the start
    of the document. When changes are accepted/rejected, positions are
    recalculated for all pending changes.

    Attributes:
        id: Unique identifier (format: "TC_<timestamp>_<random>")
        type: INSERTION or DELETION
        position: Absolute character position in document
        length: For deletions: number of chars removed; for insertions: 0
        content: For insertions: new text; for deletions: deleted text
        user: Username who made the change
        timestamp: Unix timestamp when change was made
        status: PENDING, ACCEPTED, or REJECTED
        outline_item_id: ID of the outline item this belongs to
        merge_group: Optional group ID for related changes
    """
    id: str
    type: ChangeType
    position: int
    content: str
    user: str
    timestamp: float
    status: ChangeStatus
    outline_item_id: str
    length: int = 0
    merge_group: Optional[str] = None

    def __post_init__(self):
        """Validate data after initialization"""
        if self.position < 0:
            raise ValueError(f"Position cannot be negative: {self.position}")
        if self.type == ChangeType.DELETION and self.length <= 0:
            raise ValueError(f"Deletion must have positive length: {self.length}")

    def overlaps_range(self, start: int, end: int) -> bool:
        """Check if this change overlaps a given text range"""
        if self.type == ChangeType.INSERTION:
            return start <= self.position < end
        else:  # DELETION
            change_end = self.position + self.length
            return not (change_end <= start or self.position >= end)

    def get_display_text(self, max_length: int = 50) -> str:
        """Get abbreviated text for display in UI"""
        if len(self.content) <= max_length:
            return self.content
        return self.content[:max_length] + "..."

    def get_type_name(self) -> str:
        """Get human-readable type name"""
        return "Insertion" if self.type == ChangeType.INSERTION else "Deletion"


@dataclass
class TrackedComment:
    """
    Represents a comment anchored to a text position or change.

    Comments can be standalone (anchored to text) or linked to a
    specific change for discussion.

    Attributes:
        id: Unique identifier (format: "CO_<timestamp>_<random>")
        position: Anchor position in document
        length: Selection length (0 for point comments)
        user: Username who created the comment
        timestamp: Unix timestamp when comment was created
        text: Comment content
        resolved: Whether comment has been marked as resolved
        outline_item_id: ID of the outline item this belongs to
        linked_change_id: Optional ID of associated TrackedChange
    """
    id: str
    position: int
    user: str
    timestamp: float
    text: str
    outline_item_id: str
    length: int = 0
    resolved: bool = False
    linked_change_id: Optional[str] = None

    def overlaps_range(self, start: int, end: int) -> bool:
        """Check if this comment overlaps a given text range"""
        comment_end = self.position + max(1, self.length)
        return not (comment_end <= start or self.position >= end)

    def get_anchor_text(self) -> str:
        """Get text description of anchor point"""
        if self.length > 0:
            return f"Position {self.position}-{self.position + self.length}"
        return f"Position {self.position}"


class TrackChangesManager(QObject):
    """
    Manages all tracked changes and comments for a single outline item.

    Responsibilities:
    - Capture new changes from editor
    - Intelligently merge rapid consecutive edits
    - Accept/reject changes and recalculate positions
    - Manage comments and their lifecycle
    - Provide access to changes for UI and persistence

    Signals:
        changesUpdated: Emitted when changes list is modified
        commentsUpdated: Emitted when comments list is modified
    """

    changesUpdated = pyqtSignal()
    commentsUpdated = pyqtSignal()

    def __init__(self, outline_item):
        QObject.__init__(self)
        self.outline_item = outline_item

        # Change storage
        self.pending_changes: List[TrackedChange] = []
        self.accepted_changes: List[TrackedChange] = []
        self.rejected_changes: List[TrackedChange] = []

        # Comment storage
        self.comments: List[TrackedComment] = []

        # Merge timer for grouping rapid edits
        self.merge_timer = QTimer()
        self.merge_timer.setSingleShot(True)
        self.merge_timer.setInterval(3000)  # 3 second window for merging
        self.merge_timer.timeout.connect(self._finalizeMergeGroup)

        # Merge time window (in seconds) - changes within this window can be merged
        self._merge_time_window = 3.0

        # Current merge group ID
        self.current_merge_group: Optional[str] = None

        # Last change time for optimization
        self._last_change_time = 0

    def addChange(self, change: TrackedChange, from_load: bool = False):
        """
        Add a new tracked change, potentially merging with recent edits.

        Args:
            change: The TrackedChange to add
            from_load: If True, skip merging logic (loading from file)
        """
        # When loading from file, just add directly
        if from_load:
            if change.status == ChangeStatus.PENDING:
                self.pending_changes.append(change)
            elif change.status == ChangeStatus.ACCEPTED:
                self.accepted_changes.append(change)
            else:
                self.rejected_changes.append(change)
            self.changesUpdated.emit()
            return

        # Try to merge with last pending change
        if self.pending_changes and not from_load:
            last_change = self.pending_changes[-1]
            if self._shouldMerge(change, last_change):
                self._mergeChanges(last_change, change)
                self.merge_timer.stop()
                self.merge_timer.start()
                self.changesUpdated.emit()
                return

        # No merge: add as new change
        if not self.current_merge_group:
            self.current_merge_group = self._generateMergeGroupId()

        change.merge_group = self.current_merge_group
        self.pending_changes.append(change)

        # Reset merge timer
        self.merge_timer.stop()
        self.merge_timer.start()

        self._last_change_time = time.time()
        self.changesUpdated.emit()

        LOGGER.debug(f"Added {change.get_type_name()} at position {change.position}: '{change.get_display_text()}'")

    def _shouldMerge(self, new_change: TrackedChange, last_change: TrackedChange) -> bool:
        """
        Determine if two changes should be merged.

        Merge criteria:
        - Same user
        - Same type (both insertions or both deletions)
        - Within merge time window of each other
        - Adjacent or overlapping positions
        - Both pending status

        Args:
            new_change: The new change to potentially merge
            last_change: The most recent existing change

        Returns:
            True if changes should merge, False otherwise
        """
        # Must be same user and type
        if new_change.user != last_change.user:
            LOGGER.debug(f"Merge rejected: different users ({new_change.user} vs {last_change.user})")
            return False
        if new_change.type != last_change.type:
            LOGGER.debug(f"Merge rejected: different types ({new_change.type} vs {last_change.type})")
            return False

        # Must both be pending
        if last_change.status != ChangeStatus.PENDING:
            LOGGER.debug("Merge rejected: last change not pending")
            return False

        # Must be within time window
        time_diff = new_change.timestamp - last_change.timestamp
        if time_diff > self._merge_time_window:
            LOGGER.debug(f"Merge rejected: time diff {time_diff:.3f}s > {self._merge_time_window}s")
            return False

        # Must be adjacent positions
        if new_change.type == ChangeType.INSERTION:
            # New insertion must be right after last insertion
            expected_pos = last_change.position + len(last_change.content)
            is_adjacent = new_change.position == expected_pos
            if not is_adjacent:
                LOGGER.debug(f"Merge rejected: insertion not adjacent (expected {expected_pos}, got {new_change.position})")
            else:
                LOGGER.debug(f"Merge accepted: adjacent insertion at position {new_change.position}")
            return is_adjacent

        elif new_change.type == ChangeType.DELETION:
            # Backspace: new deletion is before last (position = last_position - new_length)
            # Delete key: new deletion is at same position
            is_adjacent = (new_change.position == last_change.position or
                          new_change.position == last_change.position - new_change.length)
            if not is_adjacent:
                LOGGER.debug(f"Merge rejected: deletion not adjacent (last_pos={last_change.position}, new_pos={new_change.position})")
            else:
                LOGGER.debug(f"Merge accepted: adjacent deletion at position {new_change.position}")
            return is_adjacent

        return False

    def _mergeChanges(self, existing: TrackedChange, new: TrackedChange):
        """
        Merge a new change into an existing change.

        For insertions: Concatenate content
        For deletions: Extend length and content

        Args:
            existing: The change to merge into (modified in-place)
            new: The new change to merge
        """
        if new.type == ChangeType.INSERTION:
            # Append new text to existing insertion
            existing.content += new.content
            existing.timestamp = new.timestamp  # Update to latest time

        elif new.type == ChangeType.DELETION:
            # Extend deletion
            if new.position < existing.position:
                # Backspace: prepend content, adjust position
                existing.content = new.content + existing.content
                existing.position = new.position
            else:
                # Delete key: append content
                existing.content += new.content

            existing.length += new.length
            existing.timestamp = new.timestamp

        LOGGER.debug(f"Merged {new.get_type_name()} into existing change")

    def _finalizeMergeGroup(self):
        """Called after 500ms of no changes - finalizes the current merge group"""
        if self.current_merge_group:
            LOGGER.debug(f"Finalized merge group: {self.current_merge_group}")
            self.current_merge_group = None

    def acceptChange(self, change_id: str):
        """
        Accept a tracked change and update document positions.

        Args:
            change_id: ID of the change to accept
        """
        change = self._getChangeById(change_id, self.pending_changes)
        if not change:
            LOGGER.warning(f"Cannot accept change: {change_id} not found")
            return

        # Move from pending to accepted
        self.pending_changes.remove(change)
        change.status = ChangeStatus.ACCEPTED
        self.accepted_changes.append(change)

        # Recalculate all positions
        self._recalculatePositions()

        self.changesUpdated.emit()
        LOGGER.info(f"Accepted {change.get_type_name()} at position {change.position}")

    def rejectChange(self, change_id: str):
        """
        Reject a tracked change and update document positions.

        Args:
            change_id: ID of the change to reject
        """
        change = self._getChangeById(change_id, self.pending_changes)
        if not change:
            LOGGER.warning(f"Cannot reject change: {change_id} not found")
            return

        # Move from pending to rejected
        self.pending_changes.remove(change)
        change.status = ChangeStatus.REJECTED
        self.rejected_changes.append(change)

        # Recalculate all positions
        self._recalculatePositions()

        self.changesUpdated.emit()
        LOGGER.info(f"Rejected {change.get_type_name()} at position {change.position}")

    def acceptAllChanges(self):
        """Accept all pending changes"""
        while self.pending_changes:
            change = self.pending_changes[0]
            self.acceptChange(change.id)

    def rejectAllChanges(self):
        """Reject all pending changes"""
        while self.pending_changes:
            change = self.pending_changes[0]
            self.rejectChange(change.id)

    def _recalculatePositions(self):
        """
        Recalculate positions for all pending changes after accept/reject.

        Algorithm:
        1. Sort all changes by position
        2. Track cumulative position offset from accepted changes
        3. Update pending change positions accordingly
        """
        # Get all changes sorted by position
        all_changes = sorted(
            self.pending_changes + self.accepted_changes,
            key=lambda c: c.position
        )

        position_offset = 0

        for change in all_changes:
            if change.status == ChangeStatus.ACCEPTED:
                # Accepted changes affect the offset
                if change.type == ChangeType.INSERTION:
                    position_offset += len(change.content)
                elif change.type == ChangeType.DELETION:
                    position_offset -= change.length
            else:
                # Adjust pending change position by accumulated offset
                change.position += position_offset

        # Also adjust comments
        for comment in self.comments:
            # Comments need similar position adjustment
            # (Implementation depends on how we want to handle this)
            pass

        # Coalesce changes after recalculating positions
        self._coalesceChanges()

    def _coalesceChanges(self):
        """
        Merge adjacent pending changes from the same user and type.

        This is a retroactive merge that runs after position recalculation
        to combine changes that should logically be grouped together.
        """
        if len(self.pending_changes) < 2:
            return

        # Sort by position first
        self.pending_changes.sort(key=lambda c: c.position)

        merged = []
        current = self.pending_changes[0]

        for next_change in self.pending_changes[1:]:
            if self._canCoalesce(current, next_change):
                # Merge next_change into current
                current = self._doCoalesce(current, next_change)
                LOGGER.debug(f"Coalesced changes: {current.get_display_text(20)}")
            else:
                merged.append(current)
                current = next_change

        merged.append(current)

        if len(merged) < len(self.pending_changes):
            LOGGER.info(f"Coalesced {len(self.pending_changes)} changes into {len(merged)}")
            self.pending_changes = merged

    def _canCoalesce(self, change1: TrackedChange, change2: TrackedChange) -> bool:
        """
        Check if two changes can be coalesced.

        Criteria:
        - Same user
        - Same type (both insertions or both deletions)
        - Adjacent positions
        - Within reasonable time window (10 seconds for retroactive merge)
        """
        if change1.user != change2.user:
            return False
        if change1.type != change2.type:
            return False

        # More lenient time window for retroactive coalescing
        if abs(change2.timestamp - change1.timestamp) > 10.0:
            return False

        # Check adjacency
        if change1.type == ChangeType.INSERTION:
            expected_pos = change1.position + len(change1.content)
            return change2.position == expected_pos
        elif change1.type == ChangeType.DELETION:
            # Deletions at same position or adjacent
            return (change2.position == change1.position or
                    change2.position == change1.position + change1.length)

        return False

    def _doCoalesce(self, change1: TrackedChange, change2: TrackedChange) -> TrackedChange:
        """
        Actually merge two changes into one.

        Returns the merged change (modifies change1 in place).
        """
        if change1.type == ChangeType.INSERTION:
            change1.content += change2.content
        elif change1.type == ChangeType.DELETION:
            if change2.position == change1.position:
                # Delete key: content comes after
                change1.content += change2.content
            else:
                # Backspace: content comes before
                change1.content = change2.content + change1.content
                change1.position = change2.position
            change1.length += change2.length

        # Use the later timestamp
        change1.timestamp = max(change1.timestamp, change2.timestamp)

        return change1

    def addComment(self, comment: TrackedComment, from_load: bool = False):
        """
        Add a comment.

        Args:
            comment: The TrackedComment to add
            from_load: If True, loading from file (skip signals)
        """
        self.comments.append(comment)
        if not from_load:
            self.commentsUpdated.emit()
            LOGGER.info(f"Added comment at position {comment.position}")

    def resolveComment(self, comment_id: str):
        """Mark a comment as resolved"""
        comment = self._getCommentById(comment_id)
        if comment:
            comment.resolved = True
            self.commentsUpdated.emit()
            LOGGER.info(f"Resolved comment: {comment_id}")

    def deleteComment(self, comment_id: str):
        """Delete a comment"""
        comment = self._getCommentById(comment_id)
        if comment:
            self.comments.remove(comment)
            self.commentsUpdated.emit()
            LOGGER.info(f"Deleted comment: {comment_id}")

    def getChangeAtPosition(self, position: int) -> Optional[TrackedChange]:
        """Get the first pending change at or near a position"""
        for change in self.pending_changes:
            if change.type == ChangeType.INSERTION:
                if change.position <= position < change.position + len(change.content):
                    return change
            elif change.type == ChangeType.DELETION:
                if change.position == position:
                    return change
        return None

    def getChangesInRange(self, start: int, end: int) -> List[TrackedChange]:
        """Get all pending changes overlapping a text range"""
        return [c for c in self.pending_changes if c.overlaps_range(start, end)]

    def getCommentsInRange(self, start: int, end: int) -> List[TrackedComment]:
        """Get all comments overlapping a text range"""
        return [c for c in self.comments if c.overlaps_range(start, end)]

    def hasChanges(self) -> bool:
        """Check if there are any changes or comments"""
        return bool(self.pending_changes or self.accepted_changes or
                   self.rejected_changes or self.comments)

    def getPendingCount(self) -> int:
        """Get count of pending changes"""
        return len(self.pending_changes)

    def getCommentCount(self) -> int:
        """Get count of unresolved comments"""
        return sum(1 for c in self.comments if not c.resolved)

    def _getChangeById(self, change_id: str, change_list: List[TrackedChange] = None) -> Optional[TrackedChange]:
        """Find a change by ID in a specific list or all lists"""
        if change_list is not None:
            for change in change_list:
                if change.id == change_id:
                    return change
            return None

        # Search all lists
        for change in self.pending_changes + self.accepted_changes + self.rejected_changes:
            if change.id == change_id:
                return change
        return None

    def _getCommentById(self, comment_id: str) -> Optional[TrackedComment]:
        """Find a comment by ID"""
        for comment in self.comments:
            if comment.id == comment_id:
                return comment
        return None

    @staticmethod
    def _generateChangeId() -> str:
        """Generate a unique change ID"""
        return f"TC_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"

    @staticmethod
    def _generateCommentId() -> str:
        """Generate a unique comment ID"""
        return f"CO_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"

    @staticmethod
    def _generateMergeGroupId() -> str:
        """Generate a unique merge group ID"""
        return f"MG_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"

    @staticmethod
    def getCurrentUser() -> str:
        """Get the current system username"""
        try:
            return getpass.getuser()
        except Exception:
            return "unknown"


def createTrackedChange(change_type: ChangeType, position: int, content: str,
                       outline_item_id: str, length: int = 0,
                       user: str = None) -> TrackedChange:
    """
    Factory function to create a TrackedChange with defaults.

    Args:
        change_type: INSERTION or DELETION
        position: Character position in document
        content: Inserted or deleted text
        outline_item_id: ID of the outline item
        length: For deletions, number of characters removed
        user: Username (defaults to current user)

    Returns:
        A new TrackedChange object
    """
    if user is None:
        user = TrackChangesManager.getCurrentUser()

    return TrackedChange(
        id=TrackChangesManager._generateChangeId(),
        type=change_type,
        position=position,
        content=content,
        user=user,
        timestamp=time.time(),
        status=ChangeStatus.PENDING,
        outline_item_id=outline_item_id,
        length=length
    )


def createTrackedComment(position: int, text: str, outline_item_id: str,
                        length: int = 0, linked_change_id: str = None,
                        user: str = None) -> TrackedComment:
    """
    Factory function to create a TrackedComment with defaults.

    Args:
        position: Anchor position in document
        text: Comment content
        outline_item_id: ID of the outline item
        length: Selection length (0 for point comments)
        linked_change_id: Optional ID of associated change
        user: Username (defaults to current user)

    Returns:
        A new TrackedComment object
    """
    if user is None:
        user = TrackChangesManager.getCurrentUser()

    return TrackedComment(
        id=TrackChangesManager._generateCommentId(),
        position=position,
        user=user,
        timestamp=time.time(),
        text=text,
        outline_item_id=outline_item_id,
        length=length,
        linked_change_id=linked_change_id
    )
