import telebot
import speech_recognition
from pydub import AudioSegment

token = '6409807499:AAGVgcvMykL07VnyG3K029E8xpO8R4090HY'

bot = telebot.TeleBot(token)

@bot.message_handler(commands = ['start'])
def say_hi(message):
    bot.send_message(message.chat.id, 'Чего надо, Настя?') 



def oga2wav(filename):
    new_filename = filename.replace(.oga, .wav)

    return new_filename

with speech_recognition.WavFile('vdhfvhdsaf') as source:
    wav_audio = recognize_google()


bot.polling()


