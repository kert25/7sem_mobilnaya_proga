package ru.tulsu.mobileprogramming.popupmenu

import android.app.Activity
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.os.Bundle
import android.view.MenuItem
import android.view.View
import android.widget.Button
import android.widget.ImageView
import android.widget.PopupMenu
import android.widget.TextView
import android.widget.Toast

/**
 * Экран с тремя компонентами, у каждого своё всплывающее меню.
 *
 * Меню описываются в res/menu: popup_menu_image.xml (свойства пунктов),
 * popup_menu_colors.xml (значки с перекраской) и popup_menu_size.xml
 * (размер шрифта — задание для самостоятельной работы). В отличие от меню
 * Activity, всплывающее меню не привязано к ActionBar: оно создаётся
 * конструктором PopupMenu(this, якорь) и показывается рядом с компонентом-
 * якорем методом show().
 */
class MainActivity : Activity() {

    private lateinit var imageView: ImageView
    private lateinit var button: Button
    private lateinit var textView: TextView
    private lateinit var stateLabel: TextView

    /** Текущий размер шрифта текста в sp. */
    private var textSizeSp = DEFAULT_TEXT_SIZE_SP

    /** Выбранный цвет фона текста; null — цвет ещё не выбирали. */
    private var colorChoice: ColorChoice? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        imageView = findViewById(R.id.imageView)
        button = findViewById(R.id.button)
        textView = findViewById(R.id.textView)
        stateLabel = findViewById(R.id.stateLabel)

        // Восстанавливаем состояние до первого применения: при повороте
        // Activity создаётся заново и без этого вернулось бы к исходному виду.
        restoreState(savedInstanceState)
        applyColor()
        applyTextSize()

        // Каждому компоненту — свой якорь и своё меню.
        imageView.setOnClickListener { anchor -> showImageMenu(anchor) }
        button.setOnClickListener { anchor -> showColorMenu(anchor) }
        textView.setOnClickListener { anchor -> showSizeMenu(anchor) }
    }

    /**
     * Первое меню — для изображения. Показывает свойства пунктов: значок,
     * подменю, недоступный пункт и переключатель. Значки здесь не выводятся:
     * PopupMenu скрывает их, пока не вызван setForceShowIcon (см. второе меню).
     */
    private fun showImageMenu(anchor: View) {
        val popupMenu = PopupMenu(this, anchor)
        popupMenu.inflate(R.menu.popup_menu_image)
        popupMenu.setOnMenuItemClickListener { item -> onImageMenuItem(item) }
        popupMenu.show()
    }

    /**
     * Второе меню — для кнопки. Другой способ работы: пункты со значками,
     * поэтому перед показом вызывается setForceShowIcon(true).
     */
    private fun showColorMenu(anchor: View) {
        val popupMenu = PopupMenu(this, anchor)
        popupMenu.inflate(R.menu.popup_menu_colors)
        popupMenu.setOnMenuItemClickListener { item -> onColorMenuItem(item) }
        popupMenu.setForceShowIcon(true)
        popupMenu.show()
    }

    /**
     * Третье меню — для текста (п. 26 методички). Пункты-переключатели:
     * перед показом отмечается тот размер, который действует сейчас.
     */
    private fun showSizeMenu(anchor: View) {
        val popupMenu = PopupMenu(this, anchor)
        popupMenu.inflate(R.menu.popup_menu_size)
        popupMenu.setOnMenuItemClickListener { item -> onSizeMenuItem(item) }
        popupMenu.menu.findItem(currentTextSize().menuItemId)?.isChecked = true
        popupMenu.show()
    }

    /** Обрабатывает выбор пункта первого меню. */
    private fun onImageMenuItem(item: MenuItem): Boolean = when (item.itemId) {
        R.id.menu1 -> setTextResult(getString(R.string.popup_clicked, 1))
        R.id.menu2 -> setTextResult(getString(R.string.popup_clicked, 2))
        // У пункта 3 есть вложенное меню: система сама открывает подменю,
        // поэтому обработчик вызывается уже для его пункта.
        R.id.submenu -> setTextResult(getString(R.string.popup_submenu_clicked))
        R.id.menu4 -> {
            item.isChecked = true
            setTextResult(getString(R.string.popup_checked))
        }
        R.id.menu6 -> setTextResult(getString(R.string.popup_clicked, 6))
        else -> false
    }

    /** Обрабатывает выбор цвета: меняется фон и текст компонента textView. */
    private fun onColorMenuItem(item: MenuItem): Boolean {
        val choice = ColorChoice.entries.firstOrNull { it.menuItemId == item.itemId }
            ?: return false
        colorChoice = choice
        applyColor()
        textView.text = getString(choice.messageRes)
        return true
    }

    /** Обрабатывает выбор размера шрифта компонента textView. */
    private fun onSizeMenuItem(item: MenuItem): Boolean {
        val size = TextSize.entries.firstOrNull { it.menuItemId == item.itemId }
            ?: return false
        textSizeSp = size.sp
        applyTextSize()
        Toast.makeText(this, getString(R.string.size_changed, "$textSizeSp sp"), Toast.LENGTH_SHORT)
            .show()
        return true
    }

    /** Показывает в тексте результат выбора пункта первого меню. */
    private fun setTextResult(message: String): Boolean {
        textView.text = message
        return true
    }

    private fun applyColor() {
        val choice = colorChoice
        if (choice == null) {
            // Исходный вид: белая подложка из разметки и основной цвет текста.
            textView.background = ColorDrawable(getColor(R.color.surface))
            textView.setTextColor(getColor(R.color.ink))
        } else {
            textView.background = ColorDrawable(choice.color)
            textView.setTextColor(choice.textColor)
        }
        updateStateLabel()
    }

    private fun applyTextSize() {
        textView.textSize = textSizeSp.toFloat()
        updateStateLabel()
    }

    /** Подпись под заголовком: что сейчас выбрано. */
    private fun updateStateLabel() {
        stateLabel.text = getString(
            R.string.state_label,
            colorChoice?.let { getString(it.labelRes) } ?: getString(R.string.color_none),
            "$textSizeSp sp",
        )
    }

    /** Размер, который действует сейчас, — нужен, чтобы отметить пункт меню. */
    private fun currentTextSize(): TextSize =
        TextSize.entries.firstOrNull { it.sp == textSizeSp } ?: TextSize.NORMAL

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putInt(KEY_TEXT_SIZE, textSizeSp)
        outState.putString(KEY_COLOR, colorChoice?.name)
        // Текст меняется при выборе пунктов, поэтому его тоже сохраняем:
        // иначе после поворота вернулся бы текст из разметки.
        outState.putString(KEY_TEXT, textView.text.toString())
    }

    private fun restoreState(state: Bundle?) {
        textSizeSp = state?.getInt(KEY_TEXT_SIZE, DEFAULT_TEXT_SIZE_SP) ?: DEFAULT_TEXT_SIZE_SP
        val savedColor = state?.getString(KEY_COLOR)
        colorChoice = ColorChoice.entries.firstOrNull { it.name == savedColor }
        state?.getString(KEY_TEXT)?.let { textView.text = it }
    }

    /** Цвет фона текста и цвет самого текста для читаемости. */
    private enum class ColorChoice(
        val menuItemId: Int,
        val color: Int,
        val textColor: Int,
        val labelRes: Int,
        val messageRes: Int,
    ) {
        RED(R.id.red, Color.RED, Color.WHITE,
            R.string.color_red, R.string.color_red_selected),
        YELLOW(R.id.yellow, Color.YELLOW, Color.BLACK,
            R.string.color_yellow, R.string.color_yellow_selected),
        GREEN(R.id.green, Color.GREEN, Color.WHITE,
            R.string.color_green, R.string.color_green_selected),
    }

    /** Размер шрифта текста и пункт меню, который его включает. */
    private enum class TextSize(val sp: Int, val menuItemId: Int) {
        SMALL(12, R.id.size_small),
        NORMAL(16, R.id.size_normal),
        LARGE(20, R.id.size_large),
        XLARGE(24, R.id.size_xlarge),
    }

    private companion object {
        /** Размер шрифта, с которым экран открывается. */
        const val DEFAULT_TEXT_SIZE_SP = 16

        /** Ключи сохранения состояния при повороте экрана. */
        const val KEY_TEXT_SIZE = "text_size"
        const val KEY_COLOR = "color"
        const val KEY_TEXT = "text"
    }
}
