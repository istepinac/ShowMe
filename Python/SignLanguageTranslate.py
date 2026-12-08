import cv2
import numpy as np
import os
from matplotlib import pyplot as plt
import time
import mediapipe as mp
from openai import OpenAI
import asyncio
import json
import base64
import websockets
from sklearn.model_selection import train_test_split
from tensorflow.keras.utils import to_categorical
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
from tensorflow.keras.callbacks import TensorBoard
from sklearn.metrics import multilabel_confusion_matrix, accuracy_score
from project_config import project_path

mp_holistic = mp.solutions.holistic
mp_drawing = mp.solutions.drawing_utils

api_key = os.environ.get("OPENAI_API_KEY")
if not api_key:
    raise RuntimeError("OPENAI_API_KEY is missing. Add it to the project .env file.")
client = OpenAI(api_key=api_key)
text_list = []
zadnje_slovo = ' '

#Putanja kojom idu svi podaci za trening / neka sve ide u MP_Data ali cemo drugi dio mijenjati tako da lakse razvrstavati
DATA_PATH = str(project_path("SHOWME_DATA_PATH", "Data_Frames/IdejaGodine2"))

#Znakovi koje idemo trenirati 
actions= np.array(['hello', 'I love you', 'silence', 'thank you'])


#Broj videa kreiran za treniranje
no_sequences = 30

#Broj frameova za svaki video
sequence_length =  30

#Ovo ispod je kod koji radi za svaku akciju svoj poseban folder u kojem svaki video ima svoj folder sa svojih 30 frameova unutra 
#Znaci folder: Hello ima foldere 0,1,2..29 koji predstavljaju videe a u svakom tom folderu su 30 frameova i tako za svaki video

for action in actions:
    for sequence in range(no_sequences):
        try: 
            os.makedirs(os.path.join(DATA_PATH,action,str(sequence)))
        except:
            pass

model = Sequential()
model.add(LSTM(64, return_sequences=True, activation='relu', input_shape=(30,1662)))
model.add(LSTM(128, return_sequences=True, activation='relu'))
model.add(LSTM(64, return_sequences=False, activation='relu'))
model.add(Dense(64, activation='relu'))
model.add(Dense(32, activation='relu'))
model.add(Dense(actions.shape[0], activation='softmax'))

res = [.3, .2, .2, .3]

model.compile(optimizer='Adam', loss='categorical_crossentropy', metrics=['categorical_accuracy'])

#Loadat vec postojeci model
#model.load_weights('InfoKup.h5')
model.load_weights(str(project_path("SHOWME_MODEL_PATH", "h5_files/ideja3.h5")))


 
def mediapipe_detection(image, model):
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    image.flags.writeable = False
    results = model.process(image)
    image.flags.writeable = True
    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    return image, results

#Bojanje detalja da bude preglednije
def draw_styled_landmarks(image, results):
    #Detalji na licu
    mp_drawing.draw_landmarks(image, results.face_landmarks, mp_holistic.FACEMESH_TESSELATION,
                              mp_drawing.DrawingSpec(color=(80,110,10), thickness=1, circle_radius=1),
                              mp_drawing.DrawingSpec(color=(80,256,121), thickness=1, circle_radius=1))
    #Detalji na ramenima
    mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_holistic.POSE_CONNECTIONS,
                              mp_drawing.DrawingSpec(color=(80,22,10), thickness=2, circle_radius=4),
                              mp_drawing.DrawingSpec(color=(80,44,121), thickness=2, circle_radius=2))
    #Detalji na lijevoj ruci
    mp_drawing.draw_landmarks(image, results.left_hand_landmarks, mp_holistic.HAND_CONNECTIONS,
                              mp_drawing.DrawingSpec(color=(121,22,76), thickness=2, circle_radius=4),
                              mp_drawing.DrawingSpec(color=(121,44,250), thickness=2, circle_radius=2))
    #Detalji na desnoj ruci
    mp_drawing.draw_landmarks(image, results.right_hand_landmarks, mp_holistic.HAND_CONNECTIONS,
                              mp_drawing.DrawingSpec(color=(245,117,66), thickness=2, circle_radius=4),
                              mp_drawing.DrawingSpec(color=(245,66,230), thickness=2, circle_radius=2))

def extract_keypoints(results):
        pose = np.array([[res.x, res.y, res.z, res.visibility] for res in results.pose_landmarks.landmark]).flatten() if results.pose_landmarks else np.zeros(33*4)
        face = np.array([[res.x, res.y, res.z] for res in results.face_landmarks.landmark]).flatten() if results.face_landmarks else np.zeros(468*3)
        lh = np.array([[res.x, res.y, res.z] for res in results.left_hand_landmarks.landmark]).flatten() if results.left_hand_landmarks else np.zeros(21*3)
        rh = np.array([[res.x, res.y, res.z] for res in results.right_hand_landmarks.landmark]).flatten() if results.right_hand_landmarks else np.zeros(21*3)
        return np.concatenate([pose, face, lh, rh])

def grammar(zadnje_slovo):
    # Dodaj trenutni tekst u listu
    text_list.append(zadnje_slovo)

    # Ako ukupna duljina teksta premaši ili dostigne 20 znakova
    if len(''.join(text_list)) >= 5:
        # Spoji tekstove iz liste u jedan
        combined_text = ''.join(text_list)

        # Pozovi GPT-3.5-turbo za predikciju
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": "Dobit ćeš izjave, a tvoj zadatak je ispraviti ih u standardni hrvatski jezik."
                },
                {
                    "role": "user",
                    "content": combined_text
                }
            ],
            temperature=0,
            max_tokens=256,
            top_p=1,
            frequency_penalty=0,
            presence_penalty=0
        )

        # Ispisi odgovor
        print(response.choices[0].message.content)

        # Isprazni listu za sljedeći ciklus
        text_list.clear()

    return zadnje_slovo

colors = [(245, 117, 16), (117, 245, 16), (16, 117, 245), (30,210,13), (30,210,13), (30,210,13), (30,210,13), (30,210,13), (30,210,13), (30,210,13)]
def prob_viz(res, actions, input_frame, colors):
    output_frame = input_frame.copy()
    for num, prob in enumerate(res):
        cv2.rectangle(output_frame, (0, 60+num*40), (int(prob*100), 90+num*40), colors[num], -1)
        cv2.putText(output_frame, actions[num], (0, 85+num*40), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255), 2, cv2.LINE_AA)

    return output_frame

async def send_frames(websocket, path):
    cap = cv2.VideoCapture(0)
    sequence = []
    sentence = []
    predictions = []
    threshold = 0.5
    sentence_length = len(' '.join(sentence))
    title_width = 0
    start_time = time.time()

    # Set mediapipe model 
    with mp_holistic.Holistic(min_detection_confidence=0.5, min_tracking_confidence=0.5) as holistic:
        while cap.isOpened():

            # Read feed
            ret, frame = cap.read()

            # Make detections
            image, results = mediapipe_detection(frame, holistic)
            #print(results)

            #Titles Shape and everything
            height, width, channels = image.shape
            middle_x = width // 2
            title_width = sentence_length * 16
            title_backgroud_color = (100, 200, 50)

            left_side_x = middle_x - (title_width // 2)
            right_side_x = middle_x + (title_width // 2)

            blank_image = np.zeros((height, width, channels), dtype=np.uint8)
            
            # Nacrtaj detalje za pračenje
            #draw_styled_landmarks(image, results)
            
            # 2. Prediction logic
            keypoints = extract_keypoints(results)
            sequence.append(keypoints)
            sequence = sequence[-30:]

            '''#Spremanje predikcija da se šalje GPT-u
            if actions[np.argmax(10)] != zadnje_slovo:
                zadnje_slovo = grammar(actions[np.argmax(10)])'''
            
            if len(sequence) == 30:
                res = model.predict(np.expand_dims(sequence, axis=0))[0]
                #print(actions[np.argmax(res)])
                predictions.append(np.argmax(res))

                #3. Viz logic
                if np.unique(predictions[-10:])[0]==np.argmax(res): 
                    if res[np.argmax(res)] > threshold: 
                        
                        if len(sentence) > 0: 
                            if actions[np.argmax(res)] != sentence[-1]:
                                sentence.append(actions[np.argmax(res)])
                                start_time = time.time()
                        else:
                            sentence.append(actions[np.argmax(res)])

                if len(sentence) > 6: 
                    sentence = sentence[-6:]

                sentence_length = len(' '.join(sentence))

                # Viz probabilities
                #image = prob_viz(res, actions, image, colors)
                
            cv2.rectangle(blank_image, (left_side_x, 600), (right_side_x, 640), title_backgroud_color, -1)
            result = cv2.addWeighted(image, 1, blank_image,  0.5, 0)
            cv2.putText(result, ' '.join(sentence), (left_side_x + 5, 630), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2, cv2.LINE_AA)
            
            end_time = time.time()
            time_diffrance = end_time - start_time
            # Show to screen
            if (title_width == 0 or time_diffrance > 5):
                _, buffer = cv2.imencode('.jpg', image)
                frame_base64 = base64.b64encode(buffer).decode('utf-8')

                frame_data = {
                    'image': frame_base64
                }

                await websocket.send(json.dumps(frame_data))

            else:
                _, buffer = cv2.imencode('.jpg', result)
                frame_base64 = base64.b64encode(buffer).decode('utf-8')

                frame_data = {
                    'image': frame_base64
                }

                await websocket.send(json.dumps(frame_data))

    cap.release()

    pose = []
    for res in results.pose_landmarks.landmark:
        test = np.array([res.x, res.y, res.z, res.visibility])
        pose.append(test)

    
    result_test=extract_keypoints(results).shape 

    np.save('0',result_test) #spremanje/pamcenje keypointa 

    label_map = {label:num for num,label in enumerate(actions)}

    sequences, labels =[],[]
    for action in actions:
        for sequence in range(no_sequences):
            window = []
            for frame_num in range(sequence_length):
                res = np.load(os.path.join(DATA_PATH,action,str(sequence), "{}.npy".format(frame_num)))
                window.append(res)
            sequences.append(window)
            labels.append(label_map[action])

    X=np.array(sequences)

    y=to_categorical(labels).astype(int)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.05)

    log_dir = os.path.join('Logs')
    tb_callback = TensorBoard(log_dir=log_dir)

    res = model.predict(X_test)

    yhat = model.predict(X_test)

    ytrue = np.argmax(y_test, axis=1).tolist()
    yhat = np.argmax(yhat, axis=1).tolist()


start_server = websockets.serve(send_frames, "localhost", 9300)

asyncio.get_event_loop().run_until_complete(start_server)
asyncio.get_event_loop().run_forever()
