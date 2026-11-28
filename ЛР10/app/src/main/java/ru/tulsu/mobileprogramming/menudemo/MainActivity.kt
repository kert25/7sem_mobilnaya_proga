package ru.tulsu.mobileprogramming.menudemo

import android.app.Activity
import android.os.Bundle
import android.view.Menu
import android.view.MenuItem
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

/**
 * Экран-образец для демонстрации работы с меню.
 *
 * Меню описывается в res/menu/menu_main.xml, подключается в onCreateOptionsMenu
 * методом MenuInflater.inflate и обрабатывается в onOptionsItemSelected.
 * Шесть пунктов меню объединены в две группы с android:checkableBehavior="single"
 * и работают как переключатели: первая группа меняет фон экрана, вторая —
 * размер текста. Ещё два пункта не переключатели: «О приложении» показывает
 * Toast, «Сбросить» возвращает оформление по умолчанию.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private lateinit var title: TextView
    private lateinit var stateLabel: TextView
    private lateinit var sampleText: TextView
    private lateinit var hint: TextView

    /** Текущий набор цветов экрана. */
    private var palette = Palette.LIGHT

    /** Текущий размер текста образца. */
    private var textSize = TextSize.NORMAL

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        root = findViewById(R.id.rootLayout)
        title = findViewById(R.id.title)
        stateLabel = findViewById(R.id.stateLabel)
        sampleText = findViewById(R.id.sampleText)
        hint = findViewById(R.id.hint)

        restoreState(savedInstanceState)
        applyPalette()
        applyTextSize()
    }

    /**
     * Создаёт меню Activity из XML-ресурса и отмечает выбранные пункты:
     * метод вызывается один раз при первом показе меню и после каждого
     * invalidateOptionsMenu.
     */
    override fun onCreateOptionsMenu(menu: Menu): Boolean {
        // inflate переносит пункты из res/menu/menu_main.xml в объект Menu.
        menuInflater.inflate(R.menu.menu_main, menu)
        // В группе с checkableBehavior="single" отмеченный пункт выглядит как
        // выбранная радиокнопка, поэтому отмечаем текущий выбор вручную.
        menu.findItem(palette.menuItemId)?.isChecked = true
        menu.findItem(textSize.menuItemId)?.isChecked = true
        return true
    }

    /** Обрабатывает выбор пункта меню: сравнивает идентификаторы через when. */
    override fun onOptionsItemSelected(item: MenuItem): Boolean = when (item.itemId) {
        R.id.theme_light -> selectPalette(Palette.LIGHT)
        R.id.theme_dark -> selectPalette(Palette.DARK)
        R.id.theme_blue -> selectPalette(Palette.BLUE)
        R.id.font_small -> selectTextSize(TextSize.SMALL)
        R.id.font_normal -> selectTextSize(TextSize.NORMAL)
        R.id.font_large -> selectTextSize(TextSize.LARGE)
        R.id.action_about -> {
            showMessage(getString(R.string.about_toast))
            true
        }
        R.id.action_reset -> resetSettings()
        else -> super.onOptionsItemSelected(item)
    }

    /** Сохраняет выбранное оформление при повороте экрана. */
    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString(KEY_PALETTE, palette.name)
        outState.putString(KEY_TEXT_SIZE, textSize.name)
    }

    /** Меняет фон экрана и цвета текста, не пересоздавая Activity. */
    private fun selectPalette(value: Palette): Boolean {
        palette = value
        applyPalette()
        // Отметки переключателей расставляет onCreateOptionsMenu, поэтому
        // меню пересоздаётся: без этого выбранный пункт остался бы неотмеченным.
        invalidateOptionsMenu()
        return true
    }

    /** Меняет размер текста образца. */
    private fun selectTextSize(value: TextSize): Boolean {
        textSize = value
        applyTextSize()
        invalidateOptionsMenu()
        return true
    }

    /** Возвращает оформление по умолчанию и показывает подтверждение. */
    private fun resetSettings(): Boolean {
        palette = Palette.LIGHT
        textSize = TextSize.NORMAL
        applyPalette()
        applyTextSize()
        // Программная смена состояния не проходит через обработчик нажатия,
        // поэтому меню пересоздаётся — иначе отметки остались бы на старых
        // пунктах.
        invalidateOptionsMenu()
        showMessage(getString(R.string.reset_toast))
        return true
    }

    private fun applyPalette() {
        root.setBackgroundColor(getColor(palette.backgroundRes))
        title.setTextColor(getColor(palette.primaryRes))
        sampleText.setTextColor(getColor(palette.primaryRes))
        stateLabel.setTextColor(getColor(palette.secondaryRes))
        hint.setTextColor(getColor(palette.secondaryRes))
        updateStateLabel()
    }

    private fun applyTextSize() {
        sampleText.textSize = textSize.sp.toFloat()
        updateStateLabel()
    }

    /** Показывает текущее оформление под заголовком экрана. */
    private fun updateStateLabel() {
        stateLabel.text = getString(
            R.string.state_label,
            getString(palette.nameRes),
            getString(textSize.nameRes),
        )
    }

    private fun showMessage(message: String) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show()
    }

    private fun restoreState(state: Bundle?) {
        val savedPalette = state?.getString(KEY_PALETTE)
        val savedSize = state?.getString(KEY_TEXT_SIZE)
        palette = Palette.entries.firstOrNull { it.name == savedPalette } ?: Palette.LIGHT
        textSize = TextSize.entries.firstOrNull { it.name == savedSize } ?: TextSize.NORMAL
    }

    /** Набор цветов экрана: фон, основной и второстепенный цвет текста. */
    private enum class Palette(
        val backgroundRes: Int,
        val primaryRes: Int,
        val secondaryRes: Int,
        val nameRes: Int,
        val menuItemId: Int,
    ) {
        LIGHT(R.color.bg_light, R.color.ink_light, R.color.muted_light,
            R.string.theme_light, R.id.theme_light),
        DARK(R.color.bg_dark, R.color.ink_dark, R.color.muted_dark,
            R.string.theme_dark, R.id.theme_dark),
        BLUE(R.color.bg_blue, R.color.ink_blue, R.color.muted_blue,
            R.string.theme_blue, R.id.theme_blue),
    }

    /** Размер текста образца и пункт меню, который его включает. */
    private enum class TextSize(val sp: Int, val nameRes: Int, val menuItemId: Int) {
        SMALL(16, R.string.size_small, R.id.font_small),
        NORMAL(20, R.string.size_normal, R.id.font_normal),
        LARGE(26, R.string.size_large, R.id.font_large),
    }

    private companion object {
        /** Ключи сохранения состояния при повороте экрана. */
        const val KEY_PALETTE = "palette"
        const val KEY_TEXT_SIZE = "text_size"
    }
}
