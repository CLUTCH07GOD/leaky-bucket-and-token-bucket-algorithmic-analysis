# Traffic Shaping Simulator (Streamlit)

Computer Networks (Integrated) 22CSE52, Group 5: Traffic Shaping and QoS.

## Run
    pip install -r requirements.txt
    streamlit run app.py

The page opens in the browser (http://localhost:8501). All input is entered on the page.

## Files
- `app.py`: the web page (inputs and outputs)
- `shaping.py`: the token bucket and leaky bucket simulators, traffic generators, metrics and graphs
- `sample_packets.csv`: an example packet file for the upload option

## Packet file format (CSV)
    arrival_time,size
    0.0,400
    0.1,400

Arrival time is in seconds and size in bytes.
