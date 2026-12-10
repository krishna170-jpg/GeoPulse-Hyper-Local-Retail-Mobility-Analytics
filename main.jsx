import React from "react";
import { createRoot } from "react-dom/client";
import { Provider } from "react-redux";
import { createStore, combineReducers, applyMiddleware } from "redux";
import { taskMiddleware } from "react-palm/tasks";
import keplerGlReducer, { enhanceReduxMiddleware } from "@kepler.gl/reducers";
import App from "./App.jsx";

const reducers = combineReducers({ keplerGl: keplerGlReducer });
const store = createStore(reducers, {}, applyMiddleware(...enhanceReduxMiddleware([taskMiddleware])));

createRoot(document.getElementById("root")).render(<Provider store={store}><App /></Provider>);
