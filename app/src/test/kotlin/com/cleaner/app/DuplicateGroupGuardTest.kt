package com.cleaner.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * 「至少一个文件被保留」的回归测试。
 *
 * 这些用例只依赖纯 Kotlin 数据模型（java.io.File），不需要 Android 框架，
 * 因此可在 JVM 单元测试中直接运行：gradle test
 */
class DuplicateGroupGuardTest {

    private fun group(count: Int = 3): DuplicateGroup {
        val files = (0 until count).map { i ->
            val f = File.createTempFile("cleaner-guard-$i-", ".txt")
            f.deleteOnExit()
            FileEntry(file = f)
        }.toMutableList()
        return DuplicateGroup(hash = "fake", fileName = "a.txt", fileSize = 10L, files = files)
    }

    private fun marked(g: DuplicateGroup): Int = g.files.count { it.markedForDeletion }

    @Test
    fun lastKeptFileCannotBeMarkedForDeletion() {
        val g = group()
        assertTrue(g.setMarkedForDeletion(1, true))
        assertTrue(g.setMarkedForDeletion(2, true))
        // 只剩 index 0 未标记，再标记它必须被拒绝
        assertFalse(g.setMarkedForDeletion(0, true))
        assertFalse(g.files[0].markedForDeletion)
        assertEquals(2, marked(g))
    }

    @Test
    fun unmarkingAlwaysSucceedsAndFreesTheGuard() {
        val g = group()
        g.autoSelectKeepNewest() // 保留 1 个，标记 2 个
        assertEquals(2, marked(g))
        val kept = g.files.indexOfFirst { !it.markedForDeletion }

        // 取消另一个文件的标记后，就可以把原来的保留项标记为删除
        val other = g.files.indexOfFirst { it.markedForDeletion }
        assertTrue(g.setMarkedForDeletion(other, false))
        assertTrue(g.setMarkedForDeletion(kept, true))
        assertEquals(2, marked(g))
        assertEquals(1, g.files.count { !it.markedForDeletion })
    }

    @Test
    fun selectAllAndToggleNeverMarkEveryFile() {
        val g = group()
        g.selectAll(true)               // 全选待删除，保留 1 个
        assertEquals(1, g.files.count { !it.markedForDeletion })
        g.toggleSelectAll()             // 已全选 → 全部取消，3 个都保留
        assertEquals(3, g.files.count { !it.markedForDeletion })
        g.toggleSelectAll()             // 有未选项 → 再次全选
        assertEquals(1, g.files.count { !it.markedForDeletion })
        assertTrue(g.files.any { !it.markedForDeletion })
    }

    @Test
    fun outOfRangeIndexIsRejected() {
        val g = group(2)
        assertFalse(g.setMarkedForDeletion(-1, true))
        assertFalse(g.setMarkedForDeletion(2, true))
        assertEquals(0, marked(g))
    }

    @Test
    fun wasteSizeCountsMarkedFilesOnly() {
        val g = group()
        assertTrue(g.setMarkedForDeletion(1, true))
        assertEquals(10L, g.wasteSize())
        assertTrue(g.setMarkedForDeletion(2, true))
        assertFalse(g.setMarkedForDeletion(0, true))
        assertEquals(20L, g.wasteSize())
        assertEquals(2, g.deleteCount())
    }
}
