package ru.tulsu.mobileprogramming.notepad

import android.app.Activity
import android.content.Context
import android.content.SharedPreferences
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var sheet: LinearLayout
    private lateinit var text: EditText
    private lateinit var next: Button
    private lateinit var sheetLabel: TextView
    private lateinit var fontValue: TextView
    private lateinit var fontDecrease: Button
    private lateinit var fontIncrease: Button

    private lateinit var prefs: SharedPreferences
    private lateinit var notes: JSONArray

    private var sheetNumber = 0
    private var fontSizeSp = DEFAULT_FONT_SP

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        bindViews()

        prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        notes = loadNotes()
        sheetNumber = prefs.getInt(KEY_SHEET, 0).coerceIn(0, notes.length() - 1)
        showSheet()

        next.setOnClickListener { openNextSheet() }
        fontDecrease.setOnClickListener { changeFontSize(-FONT_STEP_SP) }
        fontIncrease.setOnClickListener { changeFontSize(FONT_STEP_SP) }
    }

    override fun onResume() {
        super.onResume()
        sheet.setBackgroundColor(getColor(SHEET_COLORS[sheetNumber]))
    }

    override fun onPause() {
        super.onPause()
        saveNote()
    }

    private fun bindViews() {
        sheet = findViewById(R.id.sheet)
        text = findViewById(R.id.text)
        next = findViewById(R.id.next)
        sheetLabel = findViewById(R.id.sheetLabel)
        fontValue = findViewById(R.id.fontValue)
        fontDecrease = findViewById(R.id.fontDecrease)
        fontIncrease = findViewById(R.id.fontIncrease)
    }

    private fun loadNotes(): JSONArray {
        val stored = prefs.getString(KEY_NOTES, null)?.let {
            try {
                JSONArray(it)
            } catch (e: Exception) {
                null
            }
        }
        return JSONArray().apply {
            for (index in SHEET_COLORS.indices) {
                put(
                    stored?.optJSONObject(index)
                        ?: JSONObject().put(FIELD_TEXT, "").put(FIELD_FONT, DEFAULT_FONT_SP)
                )
            }
        }
    }

    private fun showSheet() {
        val note = notes.getJSONObject(sheetNumber)
        sheet.setBackgroundColor(getColor(SHEET_COLORS[sheetNumber]))
        sheetLabel.text = getString(R.string.sheet_counter, sheetNumber + 1, notes.length())
        text.setText(note.optString(FIELD_TEXT, ""))
        fontSizeSp = note.optInt(FIELD_FONT, DEFAULT_FONT_SP).coerceIn(MIN_FONT_SP, MAX_FONT_SP)
        applyFontSize()
    }

    private fun saveNote() {
        notes.getJSONObject(sheetNumber)
            .put(FIELD_TEXT, text.text.toString())
            .put(FIELD_FONT, fontSizeSp)
        prefs.edit().putString(KEY_NOTES, notes.toString()).apply()
    }

    private fun openNextSheet() {
        saveNote()
        sheetNumber = (sheetNumber + 1) % notes.length()
        prefs.edit().putInt(KEY_SHEET, sheetNumber).apply()
        showSheet()
    }

    private fun changeFontSize(delta: Int) {
        val updated = (fontSizeSp + delta).coerceIn(MIN_FONT_SP, MAX_FONT_SP)
        if (updated == fontSizeSp) {
            val messageRes = if (delta < 0) R.string.font_minimum else R.string.font_maximum
            Toast.makeText(this, getString(messageRes, fontSizeSp), Toast.LENGTH_SHORT).show()
            return
        }
        fontSizeSp = updated
        applyFontSize()
        saveNote()
    }

    private fun applyFontSize() {
        text.textSize = fontSizeSp.toFloat()
        fontValue.text = getString(R.string.font_value, fontSizeSp)
    }

    companion object {
        private const val PREFS_NAME = "notepad"

        private const val KEY_NOTES = "notes"
        private const val KEY_SHEET = "sheetNumber"

        private const val FIELD_TEXT = "text"
        private const val FIELD_FONT = "font"

        private const val DEFAULT_FONT_SP = 16
        private const val MIN_FONT_SP = 12
        private const val MAX_FONT_SP = 32
        private const val FONT_STEP_SP = 4

        private val SHEET_COLORS = intArrayOf(
            R.color.sheet_1, R.color.sheet_2, R.color.sheet_3,
            R.color.sheet_4, R.color.sheet_5, R.color.sheet_6,
        )
    }
}
