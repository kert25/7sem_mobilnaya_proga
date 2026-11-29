package ru.tulsu.mobileprogramming.animation

import android.app.Activity
import android.os.Bundle
import android.view.animation.Animation
import android.view.animation.AnimationUtils
import android.widget.Button
import android.widget.ImageView
import android.widget.TextView

/**
 * Экран с анимацией восхода.
 *
 * Пять объектов сцены двигаются анимациями из res/anim. Траектории разные:
 * солнце поднимается по вертикали и увеличивается в размере (sun_rise.xml),
 * облако плывёт по горизонтали (cloud_drift.xml), птица летит по диагонали
 * (bird_flight.xml), а стрелки часов поворачиваются вокруг своего центра
 * (minute_turn.xml и hour_turn.xml).
 *
 * Анимации заданы декларативно в XML, а код только загружает их методом
 * AnimationUtils.loadAnimation и запускает у нужного компонента методом
 * startAnimation. Значения вроде «поднять на 45 % высоты родителя» описаны
 * в самом XML, поэтому одну и ту же анимацию можно повесить на другой
 * компонент, не меняя код.
 */
class MainActivity : Activity() {

    private lateinit var sun: ImageView
    private lateinit var cloud: ImageView
    private lateinit var bird: ImageView
    private lateinit var clock: ImageView
    private lateinit var hourHand: ImageView
    private lateinit var statusLabel: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        sun = findViewById(R.id.sun)
        cloud = findViewById(R.id.cloud)
        bird = findViewById(R.id.bird)
        clock = findViewById(R.id.clock)
        hourHand = findViewById(R.id.hourHand)
        statusLabel = findViewById(R.id.statusLabel)

        // Кнопка повторяет всю сцену с начала: иначе после завершения
        // анимации экран остался бы в последнем кадре.
        findViewById<Button>(R.id.replayButton).setOnClickListener { startScene() }

        // Сцена запускается сразу после создания Activity. При повороте
        // экрана Activity создаётся заново и анимация проигрывается с начала.
        startScene()
    }

    /**
     * Запускает все пять анимаций одновременно.
     *
     * Слушатель вешается на анимацию солнца до её запуска: она самая
     * заметная, и по её окончании меняется подпись в панели состояния.
     * Все пять анимаций имеют одинаковую длительность 10 секунд, поэтому
     * окончание одной совпадает с окончанием остальных.
     */
    private fun startScene() {
        statusLabel.setText(R.string.status_running)

        val sunRise = load(R.anim.sun_rise)
        sunRise.setAnimationListener(object : Animation.AnimationListener {
            override fun onAnimationStart(animation: Animation) = Unit

            override fun onAnimationRepeat(animation: Animation) = Unit

            override fun onAnimationEnd(animation: Animation) {
                statusLabel.setText(R.string.status_finished)
            }
        })

        sun.startAnimation(sunRise)
        cloud.startAnimation(load(R.anim.cloud_drift))
        bird.startAnimation(load(R.anim.bird_flight))
        clock.startAnimation(load(R.anim.minute_turn))
        hourHand.startAnimation(load(R.anim.hour_turn))
    }

    /** Загружает анимацию из res/anim: один и тот же вызов нужен всем объектам. */
    private fun load(animationId: Int): Animation =
        AnimationUtils.loadAnimation(this, animationId)
}
